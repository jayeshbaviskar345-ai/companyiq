"""Deterministic quality scoring and issue detection for stored datasets."""

from __future__ import annotations

import logging
import math
import re
from collections import Counter
from datetime import UTC, datetime
from typing import Any

import numpy as np
import pandas as pd
from pandas.api.types import (
    is_datetime64_any_dtype,
    is_numeric_dtype,
    is_object_dtype,
    is_string_dtype,
)

from app.schemas.profiles import DatasetProfileResponse
from app.schemas.quality import (
    CleaningQualityComparison,
    DataQualityResponse,
    QualityDimensionScore,
    QualityDimensions,
    QualityIssue,
    QualityLevel,
    QualitySnapshot,
    QualityStatistics,
)
from app.services.cleaning_service import cleaning_service
from app.services.dataset_service import dataset_service
from app.services.errors import DatasetServiceError
from app.services.profiling_service import profiling_service

logger = logging.getLogger(__name__)
_IDENTIFIER_COLUMN = re.compile(r"(?:^|[_\s-])(id|identifier|code|sku)(?:$|[_\s-])", re.I)
_ACCURACY_DISCLAIMER = (
    "Accuracy is an indicator based only on suspicious values and statistical anomalies. "
    "Actual business accuracy cannot be verified without trusted reference data."
)
_SCORING_METHOD = (
    "The overall quality score is the arithmetic mean of completeness, uniqueness, validity, "
    "consistency, and the accuracy indicator; each dimension has equal weight (20%)."
)


class DataQualityService:
    """Assess quality using calculations and heuristics, never an LLM."""

    def assess_frame(
        self,
        record: Any,
        frame: pd.DataFrame,
        profile: DatasetProfileResponse,
    ) -> DataQualityResponse:
        """Score a frame already loaded and profiled by a trusted backend service."""

        return self._build_report(record, frame, profile)

    def assess(self, dataset_id: str) -> DataQualityResponse:
        """Assess a dataset and compare it with a relevant saved cleaning run if present."""

        report = self._assess_dataset(dataset_id)
        try:
            lineage = cleaning_service.history(dataset_id).cleaning_history
        except DatasetServiceError:
            raise
        except Exception as error:
            logger.exception("Could not read cleaning history for quality comparison: %s", dataset_id)
            raise DatasetServiceError(500, "Cleaning history could not be read for quality comparison.") from error

        if not lineage:
            return report

        comparison_run = self._select_comparison_run(dataset_id, lineage)
        try:
            before_report = self._assess_dataset(comparison_run.input_dataset_id)
            after_report = self._assess_dataset(comparison_run.cleaned_dataset_id)
            before = self._snapshot(before_report)
            after = self._snapshot(after_report)
            delta = round(after.quality_score - before.quality_score, 2)
            if delta > 0:
                direction = f"improved by {delta:.2f} points"
            elif delta < 0:
                direction = f"decreased by {abs(delta):.2f} points"
            else:
                direction = "did not change"
            comparison = CleaningQualityComparison(
                cleaning_run_id=comparison_run.run_id,
                version_number=comparison_run.version_number,
                before=before,
                after=after,
                score_delta=delta,
                explanation=f"Quality {direction} across cleaning version {comparison_run.version_number}.",
            )
            note = (
                "Comparison uses the input and output of the latest cleaning run in this dataset lineage."
                if comparison_run.cleaned_dataset_id != dataset_id
                else "Comparison uses the cleaning run that created this dataset version."
            )
            return report.model_copy(update={"cleaning_comparison": comparison, "comparison_note": note})
        except DatasetServiceError as error:
            if error.status_code != 404:
                logger.warning("Quality comparison unavailable for dataset %s: %s", dataset_id, error.message)
            else:
                logger.info("A source or cleaned version is unavailable for quality comparison: %s", dataset_id)
            return report.model_copy(
                update={
                    "comparison_note": (
                        "A before/after comparison is unavailable because a dataset version in the cleaning run "
                        "is no longer stored or could not be assessed."
                    )
                }
            )
        except Exception:
            logger.exception("Could not calculate before/after quality scores for %s", dataset_id)
            return report.model_copy(
                update={
                    "comparison_note": "A before/after comparison could not be calculated for the saved cleaning run."
                }
            )

    @staticmethod
    def _select_comparison_run(dataset_id: str, history: list[Any]) -> Any:
        """Prefer the run that produced the requested version; roots use the latest run."""

        matching_outputs = [entry for entry in history if entry.cleaned_dataset_id == dataset_id]
        return matching_outputs[-1] if matching_outputs else history[-1]

    def _assess_dataset(self, dataset_id: str) -> DataQualityResponse:
        record, path = dataset_service.get_stored_source(dataset_id)
        profiling_service._enforce_profile_limits(record.total_rows, record.total_columns, path)
        try:
            frame = profiling_service._read_frame(path, record.file_format)
            profiling_service._enforce_profile_limits(len(frame), len(frame.columns), path)
        except DatasetServiceError:
            raise
        except Exception as error:
            logger.exception("Stored dataset could not be read for quality assessment: %s", dataset_id)
            raise DatasetServiceError(400, "The stored dataset could not be read for quality assessment.") from error

        try:
            profile = profiling_service._build_profile(
                dataset_id=record.dataset_id,
                original_filename=record.original_filename,
                file_format=record.file_format,
                frame=frame,
            )
            return self._build_report(record, frame, profile)
        except DatasetServiceError:
            raise
        except Exception as error:
            logger.exception("Dataset quality assessment failed for ID %s", dataset_id)
            raise DatasetServiceError(422, "The dataset quality assessment could not be calculated safely.") from error

    @classmethod
    def _build_report(
        cls,
        record: Any,
        frame: pd.DataFrame,
        profile: DatasetProfileResponse,
    ) -> DataQualityResponse:
        row_count, column_count = frame.shape
        total_cells = row_count * column_count
        raw_columns_by_name = {str(column): column for column in frame.columns}
        profile_columns = {column.column_name: column for column in profile.columns}
        profile_warnings = profile.warnings
        warnings_by_code: dict[str, list[Any]] = {}
        for warning in profile_warnings:
            warnings_by_code.setdefault(warning.code, []).append(warning)

        null_counts: dict[str, int] = {}
        blank_counts: dict[str, int] = {}
        missing_counts: dict[str, int] = {}
        non_null_counts: dict[str, int] = {}
        duplicate_values_by_column: dict[str, int] = {}
        total_nulls = total_blanks = total_non_null = total_duplicate_values = 0
        for raw_name in frame.columns:
            name = str(raw_name)
            series = frame[raw_name]
            null_count = int(series.isna().sum())
            blank_count = cls._blank_string_count(series)
            non_null = int(series.notna().sum())
            column_profile = profile_columns.get(name)
            duplicate_value_count = column_profile.duplicate_value_count if column_profile else 0
            null_counts[name] = null_count
            blank_counts[name] = blank_count
            missing_counts[name] = null_count + blank_count
            non_null_counts[name] = non_null
            duplicate_values_by_column[name] = duplicate_value_count
            total_nulls += null_count
            total_blanks += blank_count
            total_non_null += non_null
            total_duplicate_values += duplicate_value_count

        missing_values = total_nulls + total_blanks
        duplicate_rows = profile.statistics.total_duplicate_rows
        duplicate_row_rate = cls._ratio(duplicate_rows, row_count)
        duplicate_value_rate = cls._ratio(total_duplicate_values, total_non_null)
        completeness_score = cls._score(1 - cls._ratio(missing_values, total_cells))
        uniqueness_score = cls._score(1 - (0.5 * duplicate_row_rate + 0.5 * duplicate_value_rate))

        issues: list[QualityIssue] = []
        if row_count == 0 or column_count == 0:
            issues.append(
                QualityIssue(
                    code="dataset_empty",
                    dimension="completeness",
                    severity="Critical",
                    message="The dataset contains no data rows or no usable columns, so quality is not meaningfully scorable.",
                    recommendation="Upload or create a version containing at least one data row and one usable column, then rerun the quality check.",
                    columns=[],
                    affected_count=0,
                    affected_percentage=0.0,
                )
            )

        for name in frame.columns:
            column = str(name)
            missing_count = missing_counts[column]
            if missing_count:
                percent = cls._ratio(missing_count, row_count) * 100
                issues.append(
                    QualityIssue(
                        code="missing_values",
                        dimension="completeness",
                        severity=cls._rate_severity(percent, critical=50, high=25, medium=5),
                        message=(
                            f"Column '{column}' has {missing_count} missing value(s) "
                            f"({percent:.1f}% of rows), including blank text cells."
                        ),
                        recommendation=(
                            "Review whether these records are required. Preview a suitable numeric mean/median, "
                            "categorical mode/custom fill, or row drop before applying a change."
                        ),
                        columns=[column],
                        affected_count=missing_count,
                        affected_percentage=round(percent, 2),
                        metrics={"null_values": null_counts[column], "blank_strings": blank_counts[column]},
                    )
                )

        if duplicate_rows:
            percent = cls._ratio(duplicate_rows, row_count) * 100
            issues.append(
                QualityIssue(
                    code="duplicate_rows",
                    dimension="uniqueness",
                    severity=cls._rate_severity(percent, critical=30, high=15, medium=5),
                    message=f"The dataset contains {duplicate_rows} fully duplicated row(s) ({percent:.1f}% of rows).",
                    recommendation="Confirm which fields define a unique record, then preview and apply duplicate removal if appropriate.",
                    columns=[str(column) for column in frame.columns],
                    affected_count=duplicate_rows,
                    affected_percentage=round(percent, 2),
                )
            )

        for column in frame.columns:
            name = str(column)
            duplicate_count = duplicate_values_by_column[name]
            if duplicate_count == 0:
                continue
            percent = cls._ratio(duplicate_count, non_null_counts[name]) * 100
            identifier_like = bool(_IDENTIFIER_COLUMN.search(name))
            if identifier_like:
                severity = cls._rate_severity(percent, critical=30, high=10, medium=2)
                recommendation = (
                    "Verify that this identifier-like field should be unique. Inspect repeated keys and resolve them "
                    "at the source or with a reviewed deduplication rule."
                )
            else:
                severity = "Medium" if percent >= 80 else "Low"
                recommendation = (
                    "Repeated values can be expected in categorical fields. Confirm whether uniqueness is intended "
                    "before changing or removing any records."
                )
            issues.append(
                QualityIssue(
                    code="duplicate_values",
                    dimension="uniqueness",
                    severity=severity,
                    message=(
                        f"Column '{name}' has {duplicate_count} repeated non-null value(s) "
                        f"({percent:.1f}% of non-null cells)."
                    ),
                    recommendation=recommendation,
                    columns=[name],
                    affected_count=duplicate_count,
                    affected_percentage=round(percent, 2),
                    metrics={"identifier_like": identifier_like},
                )
            )

        invalid_counts_by_column: dict[str, int] = {str(column): 0 for column in frame.columns}
        nonfinite_by_column: dict[str, int] = {}
        for warning in warnings_by_code.get("invalid_dates", []):
            if warning.column_name is not None:
                affected_count = warning.affected_count or 0
                invalid_counts_by_column[warning.column_name] = (
                    invalid_counts_by_column.get(warning.column_name, 0) + affected_count
                )
                percent = cls._ratio(affected_count, non_null_counts.get(warning.column_name, 0)) * 100
                issues.append(
                    QualityIssue(
                        code="invalid_date_values",
                        dimension="validity",
                        severity=cls._rate_severity(percent, critical=30, high=10, medium=2),
                        message=warning.message,
                        recommendation="Review invalid date strings at their source. If coercion to missing is acceptable, preview date conversion and handle the resulting missing values explicitly.",
                        columns=[warning.column_name],
                        affected_count=affected_count,
                        affected_percentage=round(percent, 2),
                    )
                )

        for raw_column in frame.columns:
            name = str(raw_column)
            series = frame[raw_column]
            if is_numeric_dtype(series.dtype) and not is_datetime64_any_dtype(series.dtype):
                numeric = pd.to_numeric(series, errors="coerce").to_numpy(dtype="float64", na_value=np.nan)
                nonfinite_count = int((series.notna().to_numpy() & ~np.isfinite(numeric)).sum())
                if nonfinite_count:
                    nonfinite_by_column[name] = nonfinite_count
                    invalid_counts_by_column[name] += nonfinite_count
                    percent = cls._ratio(nonfinite_count, non_null_counts[name]) * 100
                    issues.append(
                        QualityIssue(
                            code="non_finite_numeric_values",
                            dimension="validity",
                            severity=cls._rate_severity(percent, critical=20, high=5, medium=1),
                            message=f"Column '{name}' contains {nonfinite_count} non-finite numeric value(s).",
                            recommendation="Replace infinite or non-finite values with a reviewed finite value or missing marker, then rerun profiling and quality checks.",
                            columns=[name],
                            affected_count=nonfinite_count,
                            affected_percentage=round(percent, 2),
                        )
                    )

        for warning in warnings_by_code.get("potentially_incorrect_data_type", []):
            name = warning.column_name
            if name is None or name not in raw_columns_by_name:
                continue
            series = frame[raw_columns_by_name[name]]
            nonblank = series.dropna().map(str).map(str.strip)
            nonblank = nonblank[nonblank != ""]
            parsed = pd.to_numeric(nonblank, errors="coerce")
            invalid_count = int(parsed.isna().sum())
            invalid_counts_by_column[name] += invalid_count
            if invalid_count:
                percent = cls._ratio(invalid_count, nonblank.size) * 100
                issues.append(
                    QualityIssue(
                        code="invalid_numeric_text_values",
                        dimension="validity",
                        severity=cls._rate_severity(percent, critical=30, high=10, medium=2),
                        message=f"Column '{name}' contains {invalid_count} non-numeric value(s) among values that otherwise look numeric.",
                        recommendation="Inspect and correct the non-numeric entries, or explicitly convert the column with errors='coerce' and then review values converted to missing.",
                        columns=[name],
                        affected_count=invalid_count,
                        affected_percentage=round(percent, 2),
                    )
                )

        invalid_values = sum(invalid_counts_by_column.values())
        validity_score = cls._score(1 - cls._ratio(invalid_values, total_non_null))

        inconsistent_counts_by_column: dict[str, int] = {str(column): 0 for column in frame.columns}
        formatting_by_column: dict[str, int] = {}
        mixed_types_by_column: dict[str, int] = {}
        for column in profile.columns:
            name = column.column_name
            if column.categorical_statistics is not None:
                count = column.categorical_statistics.inconsistent_formatting_count
                formatting_by_column[name] = count
                inconsistent_counts_by_column[name] = inconsistent_counts_by_column.get(name, 0) + count
                if count:
                    percent = cls._ratio(count, non_null_counts.get(name, 0)) * 100
                    issues.append(
                        QualityIssue(
                            code="inconsistent_text_formatting",
                            dimension="consistency",
                            severity=cls._rate_severity(percent, critical=30, high=15, medium=5),
                            message=f"Column '{name}' has {count} values that differ only by case or surrounding whitespace.",
                            recommendation="Preview whitespace trimming and categorical text standardization for this column, then confirm important category labels remain distinct.",
                            columns=[name],
                            affected_count=count,
                            affected_percentage=round(percent, 2),
                        )
                    )

        for raw_column in frame.columns:
            name = str(raw_column)
            series = frame[raw_column]
            if not (
                is_object_dtype(series.dtype)
                or is_string_dtype(series.dtype)
                or isinstance(series.dtype, pd.CategoricalDtype)
            ):
                continue
            type_counts = Counter(type(value).__name__ for value in series.dropna().tolist())
            if len(type_counts) > 1:
                mixed_count = len(series.dropna()) - max(type_counts.values())
                mixed_types_by_column[name] = mixed_count
                inconsistent_counts_by_column[name] = inconsistent_counts_by_column.get(name, 0) + mixed_count
                if mixed_count:
                    percent = cls._ratio(mixed_count, non_null_counts[name]) * 100
                    issues.append(
                        QualityIssue(
                            code="mixed_value_types",
                            dimension="consistency",
                            severity=cls._rate_severity(percent, critical=30, high=15, medium=5),
                            message=f"Column '{name}' contains {len(type_counts)} Python value types; {mixed_count} value(s) differ from the most common type.",
                            recommendation="Inspect mixed values and decide whether the column should be consistently numeric, date, or categorical before converting it.",
                            columns=[name],
                            affected_count=mixed_count,
                            affected_percentage=round(percent, 2),
                            metrics={"observed_types": len(type_counts)},
                        )
                    )

        for warning in warnings_by_code.get("date_values_stored_as_text", []):
            name = warning.column_name
            if name:
                count = warning.affected_count
                inconsistent_counts_by_column[name] = inconsistent_counts_by_column.get(name, 0) + count
                percent = cls._ratio(count, non_null_counts.get(name, 0)) * 100
                issues.append(
                    QualityIssue(
                        code="date_values_stored_as_text",
                        dimension="consistency",
                        severity="Low",
                        message=warning.message,
                        recommendation="Confirm the date format and preview date conversion for downstream sorting, filtering, and analysis.",
                        columns=[name],
                        affected_count=count,
                        affected_percentage=round(percent, 2),
                    )
                )
        for warning in warnings_by_code.get("potentially_incorrect_data_type", []):
            name = warning.column_name
            if name:
                count = non_null_counts.get(name, 0)
                inconsistent_counts_by_column[name] = inconsistent_counts_by_column.get(name, 0) + count
                percent = cls._ratio(count, non_null_counts.get(name, 0)) * 100
                issues.append(
                    QualityIssue(
                        code="numeric_values_stored_as_text",
                        dimension="consistency",
                        severity="Medium",
                        message=warning.message,
                        recommendation="Validate the column's intended meaning, then preview numeric conversion; retain text when the values are identifiers or codes.",
                        columns=[name],
                        affected_count=count,
                        affected_percentage=round(percent, 2),
                    )
                )

        inconsistent_values = sum(inconsistent_counts_by_column.values())
        consistency_score = cls._score(1 - cls._ratio(inconsistent_values, total_non_null))

        outlier_counts_by_column: dict[str, int] = {}
        numeric_values = 0
        outlier_values = 0
        for column in profile.columns:
            numeric_stats = column.numeric_statistics
            if numeric_stats is None:
                continue
            count = numeric_stats.outlier_count
            numeric_values += numeric_stats.non_null_numeric_count
            outlier_values += count
            outlier_counts_by_column[column.column_name] = count
            if count:
                percent = cls._ratio(count, numeric_stats.non_null_numeric_count) * 100
                issues.append(
                    QualityIssue(
                        code="potential_numeric_outliers",
                        dimension="accuracy_indicator",
                        severity=cls._rate_severity(percent, critical=20, high=5, medium=1),
                        message=(
                            f"Column '{column.column_name}' contains {count} potential IQR outlier value(s). "
                            "This is a statistical anomaly indicator, not proof of an inaccurate value."
                        ),
                        recommendation="Check the source records, units, and business context before deciding whether to keep, cap, or remove any values. No outliers are changed by this quality check.",
                        columns=[column.column_name],
                        affected_count=count,
                        affected_percentage=round(percent, 2),
                        metrics={
                            "outlier_lower_bound": numeric_stats.outlier_lower_bound,
                            "outlier_upper_bound": numeric_stats.outlier_upper_bound,
                            "method": "1.5xIQR",
                        },
                    )
                )

        nonfinite_total = sum(nonfinite_by_column.values())
        anomaly_count = outlier_values + nonfinite_total
        anomaly_denominator = max(numeric_values, 1)
        accuracy_score = cls._score(1 - cls._ratio(anomaly_count, anomaly_denominator))

        empty = row_count == 0 or column_count == 0
        if empty:
            completeness_score = uniqueness_score = validity_score = consistency_score = accuracy_score = 0.0

        dimensions = QualityDimensions(
            completeness=QualityDimensionScore(
                score=completeness_score,
                explanation=(
                    "Completeness is 100 minus null and blank text cells as a percentage of all dataset cells."
                    if not empty
                    else "No data rows or usable columns are present; the dimension is marked zero and the overall report is Poor."
                ),
                metrics={
                    "total_cells": total_cells,
                    "missing_values": missing_values,
                    "missing_rate_percent": round(cls._ratio(missing_values, total_cells) * 100, 2),
                },
            ),
            uniqueness=QualityDimensionScore(
                score=uniqueness_score,
                explanation="Uniqueness is the equal-weighted complement of the fully duplicated-row rate and the repeated non-null cell-value rate; repeated categories may be expected.",
                metrics={
                    "duplicate_rows": duplicate_rows,
                    "duplicate_row_rate_percent": round(duplicate_row_rate * 100, 2),
                    "duplicate_values": total_duplicate_values,
                    "duplicate_value_rate_percent": round(duplicate_value_rate * 100, 2),
                },
            ),
            validity=QualityDimensionScore(
                score=validity_score,
                explanation="Validity reflects detectable invalid date values, numeric-like text that fails numeric parsing, and non-finite numeric values; it does not assert business correctness.",
                metrics={
                    "invalid_values": invalid_values,
                    "non_null_cells": total_non_null,
                    "invalid_rate_percent": round(cls._ratio(invalid_values, total_non_null) * 100, 2),
                },
            ),
            consistency=QualityDimensionScore(
                score=consistency_score,
                explanation="Consistency reflects case/whitespace category variants, mixed Python value types, and date or numeric fields stored as text.",
                metrics={
                    "inconsistent_values": inconsistent_values,
                    "non_null_cells": total_non_null,
                    "inconsistent_rate_percent": round(cls._ratio(inconsistent_values, total_non_null) * 100, 2),
                },
            ),
            accuracy_indicator=QualityDimensionScore(
                score=accuracy_score,
                explanation=(
                    "This accuracy indicator is 100 minus the rate of IQR outliers and non-finite numeric values among numeric observations. It is not verified business accuracy."
                    if numeric_values
                    else "No numeric observations were available for anomaly analysis; the indicator is neutral and does not verify business accuracy."
                ),
                metrics={
                    "potential_outlier_values": outlier_values,
                    "non_finite_numeric_values": nonfinite_total,
                    "numeric_observations": numeric_values,
                    "anomaly_rate_percent": round(cls._ratio(anomaly_count, numeric_values) * 100, 2),
                },
            ),
        )
        score = 0.0 if empty else round(
            sum(
                dimension.score
                for dimension in (
                    dimensions.completeness,
                    dimensions.uniqueness,
                    dimensions.validity,
                    dimensions.consistency,
                    dimensions.accuracy_indicator,
                )
            )
            / 5,
            2,
        )
        quality_stats = QualityStatistics(
            total_rows=row_count,
            total_columns=column_count,
            total_cells=total_cells,
            missing_values=missing_values,
            duplicate_rows=duplicate_rows,
            duplicate_values=total_duplicate_values,
            invalid_values=invalid_values,
            inconsistent_values=inconsistent_values,
            potential_outlier_values=outlier_values,
            memory_usage_bytes=profile.statistics.memory_usage_bytes,
        )
        severity_order = {"Critical": 0, "High": 1, "Medium": 2, "Low": 3}
        issues.sort(key=lambda issue: (severity_order[issue.severity], issue.code, issue.columns))
        column_order = [str(column) for column in frame.columns]
        affected_columns = [
            name for name in column_order if any(name in issue.columns for issue in issues)
        ]
        return DataQualityResponse(
            dataset_id=record.dataset_id,
            original_filename=record.original_filename,
            file_format=record.file_format,
            evaluated_at=datetime.now(UTC),
            quality_score=score,
            quality_level=cls._level(score),
            scoring_method=_SCORING_METHOD,
            dimensions=dimensions,
            statistics=quality_stats,
            issues=issues,
            affected_columns=affected_columns,
            accuracy_disclaimer=_ACCURACY_DISCLAIMER,
        )

    @staticmethod
    def _blank_string_count(series: pd.Series) -> int:
        if not (
            is_object_dtype(series.dtype)
            or is_string_dtype(series.dtype)
            or isinstance(series.dtype, pd.CategoricalDtype)
        ):
            return 0
        return int(series.map(lambda value: isinstance(value, str) and not value.strip()).sum())

    @staticmethod
    def _ratio(numerator: int | float, denominator: int | float) -> float:
        if denominator <= 0:
            return 0.0
        value = float(numerator) / float(denominator)
        return value if math.isfinite(value) else 0.0

    @classmethod
    def _score(cls, proportion: float) -> float:
        return round(max(0.0, min(100.0, proportion * 100.0)), 2)

    @staticmethod
    def _rate_severity(
        percentage: float,
        *,
        critical: float,
        high: float,
        medium: float,
    ) -> str:
        if percentage >= critical:
            return "Critical"
        if percentage >= high:
            return "High"
        if percentage >= medium:
            return "Medium"
        return "Low"

    @staticmethod
    def _level(score: float) -> QualityLevel:
        if score >= 90:
            return "Excellent"
        if score >= 75:
            return "Good"
        if score >= 50:
            return "Fair"
        return "Poor"

    @staticmethod
    def _snapshot(report: DataQualityResponse) -> QualitySnapshot:
        return QualitySnapshot(
            dataset_id=report.dataset_id,
            quality_score=report.quality_score,
            quality_level=report.quality_level,
            dimensions=report.dimensions,
        )


quality_service = DataQualityService()
