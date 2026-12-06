"""Bounded, deterministic statistical profiling for stored datasets."""

from __future__ import annotations

import logging
import math
import re
from collections import Counter, defaultdict
from datetime import UTC, date, datetime
from pathlib import Path
from time import perf_counter
from typing import Any

import numpy as np
import pandas as pd
from pandas.api.types import (
    is_bool_dtype,
    is_datetime64_any_dtype,
    is_numeric_dtype,
)

from app.core.config import settings
from app.schemas.datasets import FileFormat
from app.schemas.profiles import (
    CategoricalStatistics,
    ColumnProfile,
    DataQualityWarning,
    DatasetProfileResponse,
    DatasetStatistics,
    DateStatistics,
    NumericStatistics,
    ValueFrequency,
)
from app.services.dataset_service import dataset_service
from app.services.errors import DatasetServiceError

logger = logging.getLogger(__name__)
_DATE_COLUMN_NAME = re.compile(
    r"(?:^|[^a-z])(date|datetime|timestamp|time)(?:$|[^a-z])", re.I
)
_DATE_VALUE = re.compile(
    r"^\s*(?:\d{4}[-/]\d{1,2}[-/]\d{1,2}(?:[ T].*)?|"
    r"\d{1,2}[-/]\d{1,2}[-/]\d{2,4}(?:\s.*)?|"
    r"[A-Za-z]{3,9}\s+\d{1,2},?\s+\d{4})\s*$"
)
_IDENTIFIER_NAME = re.compile(r"(?:^|[_\s-])(id|identifier|code|sku)(?:$|[_\s-])", re.I)
_HIGH_MISSING_PERCENT = 20.0
_HIGH_CARDINALITY_PERCENT = 50.0
_HIGH_CARDINALITY_MIN_UNIQUE = 20


class ProfilingService:
    """Read bounded stored datasets and return reproducible descriptive profiles."""

    def profile_frame(self, record: Any, frame: pd.DataFrame) -> DatasetProfileResponse:
        """Build the existing profile for a frame already loaded under dataset limits."""

        return self._build_profile(
            dataset_id=record.dataset_id,
            original_filename=record.original_filename,
            file_format=record.file_format,
            frame=frame,
        )

    def profile(self, dataset_id: str) -> DatasetProfileResponse:
        record, path = dataset_service.get_stored_source(dataset_id)
        self._enforce_profile_limits(record.total_rows, record.total_columns, path)
        started = perf_counter()
        try:
            frame = self._read_frame(path, record.file_format)
            self._enforce_profile_limits(len(frame), len(frame.columns), path)
        except DatasetServiceError:
            raise
        except Exception as error:
            logger.exception("Stored dataset could not be read for profiling: %s", dataset_id)
            raise DatasetServiceError(
                400, "The stored dataset could not be read for profiling."
            ) from error

        try:
            result = self._build_profile(
                dataset_id=record.dataset_id,
                original_filename=record.original_filename,
                file_format=record.file_format,
                frame=frame,
            )
        except Exception as error:
            logger.exception("Dataset profiling failed for ID %s", dataset_id)
            raise DatasetServiceError(422, "The dataset could not be profiled safely.") from error

        logger.info(
            "Profiled dataset %s: %s rows, %s columns in %.3fs",
            dataset_id,
            len(frame),
            len(frame.columns),
            perf_counter() - started,
        )
        return result

    @staticmethod
    def _read_frame(path: Path, file_format: FileFormat) -> pd.DataFrame:
        if file_format == "csv":
            return pd.read_csv(path, encoding="utf-8-sig", on_bad_lines="error")
        engine = "openpyxl" if file_format == "xlsx" else "xlrd"
        return pd.read_excel(path, engine=engine, sheet_name=0)

    @staticmethod
    def _enforce_profile_limits(rows: int, columns: int, path: Path) -> None:
        if path.stat().st_size > settings.max_upload_size_bytes:
            raise DatasetServiceError(
                413, "The stored dataset exceeds the configured profiling file-size limit."
            )
        if rows > settings.max_dataset_rows or columns > settings.max_dataset_columns:
            raise DatasetServiceError(
                413, "The stored dataset exceeds the configured profiling dimensions."
            )
        if rows * columns > settings.max_dataset_cells:
            raise DatasetServiceError(
                413, "The stored dataset exceeds the configured profiling cell-count limit."
            )

    @classmethod
    def _build_profile(
        cls,
        dataset_id: str,
        original_filename: str,
        file_format: FileFormat,
        frame: pd.DataFrame,
    ) -> DatasetProfileResponse:
        row_count, column_count = frame.shape
        total_cells = row_count * column_count
        missing_by_column = frame.isna().sum()
        missing_cells = int(missing_by_column.sum())
        duplicate_rows = int(frame.duplicated().sum()) if row_count else 0
        memory_bytes = int(frame.memory_usage(index=True, deep=True).sum())
        warnings: list[DataQualityWarning] = []
        column_profiles: list[ColumnProfile] = []
        numeric_columns = categorical_columns = date_columns = 0

        for column_name in frame.columns:
            series = frame[column_name]
            name = str(column_name)
            source_dtype = str(series.dtype)
            missing_count = int(missing_by_column[column_name])
            non_null_count = row_count - missing_count
            missing_percentage = cls._percentage(missing_count, row_count)
            unique_count = int(series.nunique(dropna=True))
            unique_percentage = cls._percentage(unique_count, non_null_count)
            duplicate_value_count = max(non_null_count - unique_count, 0)
            parsed_dates = cls._parse_date_column(name, series)

            if parsed_dates is not None:
                detected_type = "date"
                date_columns += 1
                date_stats, invalid_count, _ = cls._date_statistics(series, parsed_dates)
                column_profiles.append(
                    ColumnProfile(
                        column_name=name,
                        detected_data_type=detected_type,
                        source_dtype=source_dtype,
                        non_null_count=non_null_count,
                        missing_count=missing_count,
                        missing_percentage=missing_percentage,
                        unique_value_count=unique_count,
                        unique_percentage=unique_percentage,
                        duplicate_value_count=duplicate_value_count,
                        date_statistics=date_stats,
                    )
                )
                if invalid_count:
                    warnings.append(
                        DataQualityWarning(
                            code="invalid_dates",
                            message=(
                                f"{invalid_count} values in '{name}' could not be parsed as dates."
                            ),
                            column_name=name,
                            affected_count=invalid_count,
                        )
                    )
                if not is_datetime64_any_dtype(series.dtype) and non_null_count:
                    warnings.append(
                        DataQualityWarning(
                            code="date_values_stored_as_text",
                            message=(
                                f"Date-like values in '{name}' are stored as {source_dtype}; "
                                "consider a date type."
                            ),
                            column_name=name,
                            affected_count=non_null_count - invalid_count,
                        )
                    )
            elif is_numeric_dtype(series.dtype) and not is_bool_dtype(series.dtype):
                detected_type = "numeric"
                numeric_columns += 1
                numeric_stats = cls._numeric_statistics(series)
                column_profiles.append(
                    ColumnProfile(
                        column_name=name,
                        detected_data_type=detected_type,
                        source_dtype=source_dtype,
                        non_null_count=non_null_count,
                        missing_count=missing_count,
                        missing_percentage=missing_percentage,
                        unique_value_count=unique_count,
                        unique_percentage=unique_percentage,
                        duplicate_value_count=duplicate_value_count,
                        numeric_statistics=numeric_stats,
                    )
                )
                if numeric_stats.outlier_count:
                    warnings.append(
                        DataQualityWarning(
                            code="potential_numeric_outliers",
                            message=(
                                f"'{name}' contains {numeric_stats.outlier_count} values outside "
                                "the "
                                "1.5×IQR bounds."
                            ),
                            column_name=name,
                            affected_count=numeric_stats.outlier_count,
                        )
                    )
            else:
                detected_type = "categorical"
                categorical_columns += 1
                categorical_stats = cls._categorical_statistics(series, non_null_count)
                column_profiles.append(
                    ColumnProfile(
                        column_name=name,
                        detected_data_type=detected_type,
                        source_dtype=source_dtype,
                        non_null_count=non_null_count,
                        missing_count=missing_count,
                        missing_percentage=missing_percentage,
                        unique_value_count=unique_count,
                        unique_percentage=unique_percentage,
                        duplicate_value_count=duplicate_value_count,
                        categorical_statistics=categorical_stats,
                    )
                )
                if categorical_stats.inconsistent_formatting_count:
                    warnings.append(
                        DataQualityWarning(
                            code="inconsistent_category_formatting",
                            message=(
                                f"'{name}' has category values that differ only by case or "
                                "surrounding whitespace."
                            ),
                            column_name=name,
                            affected_count=categorical_stats.inconsistent_formatting_count,
                        )
                    )
                if (
                    unique_count >= _HIGH_CARDINALITY_MIN_UNIQUE
                    and unique_percentage > _HIGH_CARDINALITY_PERCENT
                ):
                    warnings.append(
                        DataQualityWarning(
                            code="high_cardinality_category",
                            message=(
                                f"'{name}' has {unique_count} unique values "
                                f"({unique_percentage:.1f}% of non-null rows)."
                            ),
                            column_name=name,
                            affected_count=unique_count,
                        )
                    )
                if cls._looks_numeric_but_text(name, series):
                    warnings.append(
                        DataQualityWarning(
                            code="potentially_incorrect_data_type",
                            message=(
                                f"Most non-empty values in '{name}' are numeric but the "
                                "column is stored as text."
                            ),
                            column_name=name,
                            affected_count=non_null_count,
                        )
                    )

            if row_count > 0 and missing_percentage > _HIGH_MISSING_PERCENT:
                warnings.append(
                    DataQualityWarning(
                        code="high_missing_percentage",
                        message=f"'{name}' is missing {missing_percentage:.1f}% of its rows.",
                        column_name=name,
                        affected_count=missing_count,
                    )
                )
            if row_count > 0 and unique_count <= 1:
                warnings.append(
                    DataQualityWarning(
                        code="constant_column",
                        message=f"'{name}' has at most one distinct non-null value.",
                        column_name=name,
                        affected_count=non_null_count,
                    )
                )

        if duplicate_rows:
            warnings.append(
                DataQualityWarning(
                    code="duplicate_rows",
                    message=f"The dataset contains {duplicate_rows} duplicate row(s).",
                    affected_count=duplicate_rows,
                )
            )

        stats = DatasetStatistics(
            total_rows=row_count,
            total_columns=column_count,
            total_missing_cells=missing_cells,
            missing_cell_percentage=cls._percentage(missing_cells, total_cells),
            total_duplicate_rows=duplicate_rows,
            memory_usage_bytes=memory_bytes,
            numeric_columns=numeric_columns,
            categorical_columns=categorical_columns,
            date_columns=date_columns,
        )
        return DatasetProfileResponse(
            dataset_id=dataset_id,
            original_filename=original_filename,
            file_format=file_format,
            profiled_at=datetime.now(UTC),
            statistics=stats,
            columns=column_profiles,
            warnings=warnings,
        )

    @staticmethod
    def _percentage(numerator: int, denominator: int) -> float:
        if denominator <= 0:
            return 0.0
        return numerator * 100.0 / denominator

    @staticmethod
    def _safe_float(value: Any) -> float | None:
        try:
            result = float(value)
        except (TypeError, ValueError, OverflowError):
            return None
        return result if math.isfinite(result) else None

    @staticmethod
    def _parse_date_column(name: str, series: pd.Series) -> pd.Series | None:
        if is_numeric_dtype(series.dtype) and not is_datetime64_any_dtype(series.dtype):
            return None
        missing_mask = series.isna()
        nonblank_mask = ~missing_mask
        if pd.api.types.is_string_dtype(series.dtype) or series.dtype == object:
            nonblank_mask &= ~series.map(lambda value: isinstance(value, str) and not value.strip())
        nonblank = series[nonblank_mask]
        name_suggests_date = bool(_DATE_COLUMN_NAME.search(name))
        if not is_datetime64_any_dtype(series.dtype):
            if not name_suggests_date:
                text_values = nonblank.astype(str)
                date_like_ratio = text_values.map(
                    lambda value: bool(_DATE_VALUE.match(value))
                ).mean()
                if text_values.empty or date_like_ratio < 0.5:
                    return None
        if nonblank.empty and not name_suggests_date and not is_datetime64_any_dtype(series.dtype):
            return None
        try:
            parsed = pd.to_datetime(series, errors="coerce", format="mixed", utc=True)
        except (TypeError, ValueError, OverflowError):
            return None
        valid_count = int(parsed.notna().sum())
        if not name_suggests_date and not is_datetime64_any_dtype(series.dtype):
            ratio = valid_count / max(len(nonblank), 1)
            if ratio < 0.8:
                return None
        return parsed

    @classmethod
    def _date_statistics(
        cls, series: pd.Series, parsed_dates: pd.Series
    ) -> tuple[DateStatistics, int, int]:
        missing_mask = series.isna()
        if series.dtype == object or pd.api.types.is_string_dtype(series.dtype):
            blank_mask = series.map(lambda value: isinstance(value, str) and not value.strip())
            missing_mask |= blank_mask
        valid_mask = parsed_dates.notna() & ~missing_mask
        invalid_count = int((~missing_mask & parsed_dates.isna()).sum())
        missing_count = int(missing_mask.sum())
        valid_dates = parsed_dates[valid_mask]
        earliest: str | None = None
        latest: str | None = None
        date_range: float | None = None
        if not valid_dates.empty:
            first = valid_dates.min()
            last = valid_dates.max()
            earliest = first.isoformat().replace("+00:00", "Z")
            latest = last.isoformat().replace("+00:00", "Z")
            try:
                day_delta = last.to_pydatetime() - first.to_pydatetime()
                date_range = cls._safe_float(day_delta.total_seconds() / 86400)
            except (OverflowError, ValueError):
                date_range = None
        return (
            DateStatistics(
                earliest_date=earliest,
                latest_date=latest,
                date_range_days=date_range,
                invalid_date_count=invalid_count,
                missing_date_count=missing_count,
            ),
            invalid_count,
            missing_count,
        )

    @classmethod
    def _numeric_statistics(cls, series: pd.Series) -> NumericStatistics:
        numeric = pd.to_numeric(series, errors="coerce")
        numeric_count = int(numeric.notna().sum())
        values = numeric.to_numpy(dtype=np.float64, na_value=np.nan)
        finite = pd.Series(values[np.isfinite(values)], dtype="float64")
        if finite.empty:
            return NumericStatistics(non_null_numeric_count=numeric_count, outlier_count=0)

        mean = cls._safe_float(finite.mean())
        median = cls._safe_float(finite.median())
        modes = finite.mode(dropna=True)
        mode = cls._safe_float(modes.iloc[0]) if not modes.empty else None
        minimum = cls._safe_float(finite.min())
        maximum = cls._safe_float(finite.max())
        standard_deviation = cls._safe_float(finite.std())
        variance = cls._safe_float(finite.var())
        first_quartile = cls._safe_float(finite.quantile(0.25))
        third_quartile = cls._safe_float(finite.quantile(0.75))
        iqr = (
            cls._safe_float(third_quartile - first_quartile)
            if first_quartile is not None and third_quartile is not None
            else None
        )
        skewness = cls._safe_float(finite.skew()) if len(finite) >= 3 else None
        lower: float | None = None
        upper: float | None = None
        outlier_count = 0
        if first_quartile is not None and third_quartile is not None and iqr is not None:
            with np.errstate(over="ignore", invalid="ignore"):
                lower = cls._safe_float(first_quartile - 1.5 * iqr)
                upper = cls._safe_float(third_quartile + 1.5 * iqr)
            if lower is not None and upper is not None:
                outlier_count = int(((finite < lower) | (finite > upper)).sum())
        return NumericStatistics(
            non_null_numeric_count=numeric_count,
            mean=mean,
            median=median,
            mode=mode,
            minimum=minimum,
            maximum=maximum,
            standard_deviation=standard_deviation,
            variance=variance,
            first_quartile=first_quartile,
            third_quartile=third_quartile,
            interquartile_range=iqr,
            skewness=skewness,
            outlier_count=outlier_count,
            outlier_lower_bound=lower,
            outlier_upper_bound=upper,
        )

    @classmethod
    def _categorical_statistics(
        cls, series: pd.Series, non_null_count: int
    ) -> CategoricalStatistics:
        empty_strings = int(
            series.map(lambda value: isinstance(value, str) and not value.strip()).sum()
        )
        counts = series.value_counts(dropna=True).head(10)
        distribution = [
            ValueFrequency(
                value=cls._json_scalar(value),
                count=int(count),
                percentage=cls._percentage(int(count), non_null_count),
            )
            for value, count in counts.items()
        ]
        frequent_values = [item.value for item in distribution]
        return CategoricalStatistics(
            unique_category_count=int(series.nunique(dropna=True)),
            empty_strings_count=empty_strings,
            inconsistent_formatting_count=cls._inconsistent_formatting_count(series),
            most_frequent_values=frequent_values,
            frequency_distribution=distribution,
        )

    @staticmethod
    def _inconsistent_formatting_count(series: pd.Series) -> int:
        variants_by_normalized: dict[str, set[str]] = defaultdict(set)
        row_counts: Counter[str] = Counter()
        for value in series.dropna():
            if not isinstance(value, str) or not value.strip():
                continue
            normalized = value.strip().casefold()
            variants_by_normalized[normalized].add(value)
            row_counts[normalized] += 1
        return sum(
            row_counts[normalized]
            for normalized, variants in variants_by_normalized.items()
            if len(variants) > 1
        )

    @staticmethod
    def _json_scalar(value: Any) -> str | int | float | bool | None:
        if isinstance(value, np.generic):
            value = value.item()
        if isinstance(value, (pd.Timestamp, datetime, date)):
            return value.isoformat()
        if value is None or value is pd.NA or value is pd.NaT:
            return None
        if isinstance(value, float):
            return value if math.isfinite(value) else None
        if isinstance(value, (str, int, bool)):
            return value
        return str(value)

    @staticmethod
    def _looks_numeric_but_text(name: str, series: pd.Series) -> bool:
        if _IDENTIFIER_NAME.search(name):
            return False
        nonblank = series.dropna().map(str).map(str.strip)
        nonblank = nonblank[nonblank != ""]
        if nonblank.empty:
            return False
        parsed = pd.to_numeric(nonblank, errors="coerce")
        return int(parsed.notna().sum()) / len(nonblank) >= 0.9


profiling_service = ProfilingService()
