"""Deterministic cleaning previews, application, and version history."""

from __future__ import annotations

import logging
import math
import uuid
from datetime import UTC, datetime
from typing import Callable

import numpy as np
import pandas as pd
from pandas.api.types import (
    is_bool_dtype,
    is_datetime64_any_dtype,
    is_numeric_dtype,
    is_object_dtype,
    is_string_dtype,
)

from app.core.config import settings
from app.schemas.cleaning import (
    CleaningApplyResponse,
    CleaningChangeSummary,
    CleaningHistoryEntry,
    CleaningHistoryResponse,
    CleaningPreviewResponse,
    CleaningRequest,
    CleaningStatistics,
    ConvertDateOperation,
    ConvertNumericOperation,
    DetectDuplicatesOperation,
    DropDuplicatesOperation,
    DropMissingOperation,
    FillMissingOperation,
    HandleOutliersOperation,
    StandardizeTextOperation,
    TrimWhitespaceOperation,
)
from app.schemas.datasets import StoredDataset
from app.services.cleaning_repository import CleaningRepository
from app.services.dataset_service import dataset_service
from app.services.errors import DatasetServiceError

logger = logging.getLogger(__name__)


class CleaningService:
    """Apply an ordered cleaning plan without mutating its input dataset."""

    def load_frame(self, dataset_id: str) -> tuple[StoredDataset, pd.DataFrame]:
        """Load a bounded stored dataset for read-only analysis without changing it."""

        return self._load_frame(dataset_id)

    @property
    def repository(self) -> CleaningRepository:
        return CleaningRepository(dataset_service.repository.database_path)

    def preview(self, dataset_id: str, request: CleaningRequest) -> CleaningPreviewResponse:
        """Run operations against an in-memory copy and persist nothing."""

        record, source_frame = self._load_frame(dataset_id)
        before = self._statistics(source_frame)
        projected_frame, outcome = self._execute(source_frame, request, require_approval=False)
        projected = self._statistics(projected_frame)
        logger.info(
            "Cleaning preview completed for dataset %s: %d operations, %d to %d rows",
            dataset_id,
            len(request.operations),
            before.total_rows,
            projected.total_rows,
        )
        return CleaningPreviewResponse(
            dataset_id=record.dataset_id,
            original_rows=before.total_rows,
            projected_rows=projected.total_rows,
            original_missing_values=before.missing_values,
            projected_missing_values=projected.missing_values,
            duplicate_records_affected=outcome["duplicate_records_affected"],
            outliers_affected=outcome["outliers_affected"],
            columns_modified=outcome["columns_modified"],
            requires_outlier_removal_approval=outcome["requires_outlier_removal_approval"],
            before_statistics=before,
            projected_statistics=projected,
            proposed_changes=outcome["summary"],
        )

    def apply(self, dataset_id: str, request: CleaningRequest) -> CleaningApplyResponse:
        """Create a separate cleaned dataset version and persist its run record."""

        record, source_frame = self._load_frame(dataset_id)
        before = self._statistics(source_frame)
        cleaned_frame, outcome = self._execute(source_frame, request, require_approval=True)
        after = self._statistics(cleaned_frame)

        history_repository = self.repository
        root_dataset_id = history_repository.root_for(dataset_id)
        version_number = history_repository.next_version(root_dataset_id)
        existing_history = history_repository.list_for_root(root_dataset_id)
        source_filename = record.original_filename
        source_format = record.file_format
        try:
            root_record, _ = dataset_service.get_stored_source(root_dataset_id)
            source_filename = root_record.original_filename
            source_format = root_record.file_format
        except DatasetServiceError as error:
            if error.status_code != 404:
                raise
        cleaned_dataset = dataset_service.save_derived_frame(
            cleaned_frame,
            source_filename=source_filename,
            source_format=source_format,
            version_number=version_number,
        )
        try:
            entry = CleaningHistoryEntry(
                run_id=uuid.uuid4().hex,
                root_dataset_id=root_dataset_id,
                input_dataset_id=dataset_id,
                cleaned_dataset_id=cleaned_dataset.dataset_id,
                version_number=version_number,
                created_at=datetime.now(UTC),
                operations=[
                    operation.model_dump(mode="json", exclude_none=True)
                    for operation in request.operations
                ],
                summary=outcome["summary"],
                before_statistics=before,
                after_statistics=after,
            )
            history_repository.add(entry)
        except Exception as error:
            logger.exception(
                "Cleaning history persistence failed for derived dataset %s",
                cleaned_dataset.dataset_id,
            )
            try:
                dataset_service.delete(cleaned_dataset.dataset_id)
            except Exception:
                logger.exception(
                    "Could not remove derived dataset %s after history persistence failed",
                    cleaned_dataset.dataset_id,
                )
            raise DatasetServiceError(
                500, "The cleaned dataset was not retained because its cleaning history could not be saved."
            ) from error
        history = [*existing_history, entry]

        logger.info(
            "Cleaning applied to dataset %s: created version %d (%s)",
            dataset_id,
            version_number,
            cleaned_dataset.dataset_id,
        )
        return CleaningApplyResponse(
            source_dataset_id=dataset_id,
            root_dataset_id=root_dataset_id,
            cleaned_dataset_id=cleaned_dataset.dataset_id,
            version_number=version_number,
            cleaned_dataset=cleaned_dataset,
            cleaning_history=history,
            before_statistics=before,
            after_statistics=after,
            summary=outcome["summary"],
        )

    def history(self, dataset_id: str) -> CleaningHistoryResponse:
        """Return durable cleaning history for a root dataset or any saved version."""

        dataset_service.get_stored_source(dataset_id)
        root_dataset_id = self.repository.root_for(dataset_id)
        return CleaningHistoryResponse(
            dataset_id=dataset_id,
            root_dataset_id=root_dataset_id,
            cleaning_history=self.repository.list_for_root(root_dataset_id),
        )

    @staticmethod
    def _load_frame(dataset_id: str) -> tuple[StoredDataset, pd.DataFrame]:
        record, path = dataset_service.get_stored_source(dataset_id)
        if path.stat().st_size > settings.max_upload_size_bytes:
            raise DatasetServiceError(413, "The stored dataset exceeds the configured processing limit.")
        if (
            record.total_rows > settings.max_dataset_rows
            or record.total_columns > settings.max_dataset_columns
            or record.total_rows * record.total_columns > settings.max_dataset_cells
        ):
            raise DatasetServiceError(413, "The stored dataset exceeds the configured processing limits.")
        try:
            if record.file_format == "csv":
                frame = pd.read_csv(path, encoding="utf-8-sig", on_bad_lines="error")
            else:
                engine = "openpyxl" if record.file_format == "xlsx" else "xlrd"
                frame = pd.read_excel(path, engine=engine, sheet_name=0)
            frame.columns = [str(column) for column in frame.columns]
            if len(set(frame.columns)) != len(frame.columns):
                raise DatasetServiceError(422, "Cleaning requires unique column names.")
            if len(frame) > settings.max_dataset_rows or len(frame.columns) > settings.max_dataset_columns:
                raise DatasetServiceError(413, "The stored dataset exceeds the configured processing limits.")
            return record, frame
        except DatasetServiceError:
            raise
        except Exception as error:
            logger.exception("Could not load stored dataset %s for cleaning", dataset_id)
            raise DatasetServiceError(400, "The stored dataset could not be read for cleaning.") from error

    def _execute(
        self,
        source_frame: pd.DataFrame,
        request: CleaningRequest,
        *,
        require_approval: bool,
    ) -> tuple[pd.DataFrame, dict[str, object]]:
        frame = source_frame.copy(deep=True)
        summaries: list[CleaningChangeSummary] = []
        modified_columns: list[str] = []
        duplicate_records_affected = 0
        outliers_affected = 0
        requires_outlier_approval = False

        for operation in request.operations:
            if isinstance(operation, DropMissingOperation):
                frame, summary = self._drop_missing(frame, operation)
                summaries.append(summary)
                self._record_modified(modified_columns, summary.columns if summary.affected_values else [])
            elif isinstance(operation, FillMissingOperation):
                frame, summary = self._fill_missing(frame, operation)
                summaries.append(summary)
                self._record_modified(modified_columns, summary.columns if summary.affected_values else [])
            elif isinstance(operation, DetectDuplicatesOperation):
                summary = self._detect_duplicates(frame, operation)
                summaries.append(summary)
                duplicate_records_affected = max(duplicate_records_affected, summary.affected_rows)
            elif isinstance(operation, DropDuplicatesOperation):
                frame, summary = self._drop_duplicates(frame, operation)
                summaries.append(summary)
                duplicate_records_affected = max(duplicate_records_affected, summary.affected_rows)
                self._record_modified(modified_columns, summary.columns if summary.affected_rows else [])
            elif isinstance(operation, HandleOutliersOperation):
                frame, summary, requires_approval = self._handle_outliers(
                    frame, operation, require_approval=require_approval
                )
                summaries.append(summary)
                outliers_affected += summary.affected_values
                requires_outlier_approval |= requires_approval
                self._record_modified(modified_columns, summary.columns if summary.affected_values else [])
            elif isinstance(operation, ConvertNumericOperation):
                frame, summary = self._convert_numeric(frame, operation)
                summaries.append(summary)
                self._record_modified(modified_columns, summary.columns if summary.affected_values else [])
            elif isinstance(operation, ConvertDateOperation):
                frame, summary = self._convert_dates(frame, operation)
                summaries.append(summary)
                self._record_modified(modified_columns, summary.columns if summary.affected_values else [])
            elif isinstance(operation, StandardizeTextOperation):
                frame, summary = self._standardize_text(frame, operation)
                summaries.append(summary)
                self._record_modified(modified_columns, summary.columns if summary.affected_values else [])
            elif isinstance(operation, TrimWhitespaceOperation):
                frame, summary = self._trim_whitespace(frame, operation)
                summaries.append(summary)
                self._record_modified(modified_columns, summary.columns if summary.affected_values else [])
            else:  # pragma: no cover - Pydantic's discriminated union prevents this path.
                raise DatasetServiceError(422, "The cleaning operation is not supported.")

        return frame, {
            "summary": summaries,
            "columns_modified": modified_columns,
            "duplicate_records_affected": duplicate_records_affected,
            "outliers_affected": outliers_affected,
            "requires_outlier_removal_approval": requires_outlier_approval,
        }

    def _drop_missing(
        self, frame: pd.DataFrame, operation: DropMissingOperation
    ) -> tuple[pd.DataFrame, CleaningChangeSummary]:
        columns = self._select_columns(frame, operation.columns)
        row_mask = frame[columns].isna().any(axis=1)
        affected_rows = int(row_mask.sum())
        affected_values = int(frame.loc[row_mask, columns].isna().sum().sum())
        result = frame.loc[~row_mask].reset_index(drop=True)
        return result, CleaningChangeSummary(
            operation_type=operation.type,
            description=f"Removed {affected_rows} row(s) containing missing values.",
            affected_rows=affected_rows,
            affected_values=affected_values,
            columns=columns,
            details={"missing_values_removed": affected_values},
        )

    def _fill_missing(
        self, frame: pd.DataFrame, operation: FillMissingOperation
    ) -> tuple[pd.DataFrame, CleaningChangeSummary]:
        if operation.columns is not None:
            columns = self._select_columns(frame, operation.columns)
        elif operation.strategy in {"mean", "median"}:
            columns = [
                str(column)
                for column in frame.columns
                if is_numeric_dtype(frame[column].dtype) and not is_bool_dtype(frame[column].dtype)
            ]
        else:
            columns = list(frame.columns)
        if not columns:
            raise DatasetServiceError(422, f"No compatible columns were found for {operation.strategy} imputation.")

        result = frame.copy(deep=True)
        total_filled = 0
        changed_columns: list[str] = []
        changed_rows = pd.Series(False, index=frame.index)
        for column in columns:
            series = result[column]
            missing_count = int(series.isna().sum())
            if operation.strategy in {"mean", "median"}:
                if not is_numeric_dtype(series.dtype) or is_bool_dtype(series.dtype):
                    raise DatasetServiceError(
                        422, f"Column {column!r} must be numeric for {operation.strategy} imputation."
                    )
                if missing_count == 0:
                    continue
                non_missing = series.dropna()
                if non_missing.empty:
                    raise DatasetServiceError(
                        422, f"Column {column!r} has no values from which to calculate an imputation."
                    )
                replacement = non_missing.mean() if operation.strategy == "mean" else non_missing.median()
                if isinstance(replacement, (float, np.floating)) and not math.isfinite(float(replacement)):
                    raise DatasetServiceError(422, f"A finite imputation could not be calculated for {column!r}.")
            elif operation.strategy == "mode":
                if missing_count == 0:
                    continue
                modes = series.mode(dropna=True)
                if modes.empty:
                    raise DatasetServiceError(
                        422, f"Column {column!r} has no values from which to calculate a mode."
                    )
                replacement = modes.iloc[0]
            else:
                replacement = self._custom_replacement(series, operation.replacement_value)
                if missing_count == 0:
                    continue

            try:
                if isinstance(series.dtype, pd.CategoricalDtype) and operation.strategy == "custom":
                    filled = series.astype(object).fillna(replacement)
                else:
                    filled = series.fillna(replacement)
            except (TypeError, ValueError) as error:
                raise DatasetServiceError(
                    422, f"The selected replacement is incompatible with column {column!r}."
                ) from error
            filled_count = missing_count - int(filled.isna().sum())
            changed_rows |= series.isna() & filled.notna()
            result[column] = filled
            if filled_count:
                total_filled += filled_count
                changed_columns.append(column)

        return result, CleaningChangeSummary(
            operation_type=operation.type,
            description=f"Filled {total_filled} missing value(s) using {operation.strategy} imputation.",
            affected_rows=int(changed_rows.sum()),
            affected_values=total_filled,
            columns=changed_columns,
            details={"strategy": operation.strategy, "filled_values": total_filled},
        )

    @staticmethod
    def _custom_replacement(series: pd.Series, value: object) -> object:
        if value is None:
            raise DatasetServiceError(422, "replacement_value is required for custom imputation.")
        if series.isna().all():
            return value
        if is_numeric_dtype(series.dtype) and not is_bool_dtype(series.dtype):
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise DatasetServiceError(422, "Numeric columns require a numeric custom replacement value.")
            if not math.isfinite(float(value)):
                raise DatasetServiceError(422, "The custom replacement value must be finite.")
        if is_datetime64_any_dtype(series.dtype):
            if isinstance(value, (int, float, bool)):
                raise DatasetServiceError(422, "Date columns require a date-like custom replacement value.")
            try:
                return pd.to_datetime(value, errors="raise")
            except (TypeError, ValueError) as error:
                raise DatasetServiceError(422, "The custom replacement value is not a valid date.") from error
        return value

    def _detect_duplicates(
        self, frame: pd.DataFrame, operation: DetectDuplicatesOperation
    ) -> CleaningChangeSummary:
        columns = self._select_columns(frame, operation.columns)
        keep = self._keep_value(operation.keep)
        duplicate_count = int(frame.duplicated(subset=columns, keep=keep).sum())
        return CleaningChangeSummary(
            operation_type=operation.type,
            description=f"Detected {duplicate_count} duplicate record(s) using the selected columns.",
            affected_rows=duplicate_count,
            affected_values=0,
            columns=columns,
            details={"keep": operation.keep},
        )

    def _drop_duplicates(
        self, frame: pd.DataFrame, operation: DropDuplicatesOperation
    ) -> tuple[pd.DataFrame, CleaningChangeSummary]:
        columns = self._select_columns(frame, operation.columns)
        keep = self._keep_value(operation.keep)
        duplicate_count = int(frame.duplicated(subset=columns, keep=keep).sum())
        result = frame.drop_duplicates(subset=columns, keep=keep).reset_index(drop=True)
        return result, CleaningChangeSummary(
            operation_type=operation.type,
            description=f"Removed {duplicate_count} duplicate record(s).",
            affected_rows=duplicate_count,
            affected_values=0,
            columns=columns,
            details={"keep": operation.keep},
        )

    @staticmethod
    def _keep_value(value: str) -> str | bool:
        return False if value == "none" else value

    def _handle_outliers(
        self,
        frame: pd.DataFrame,
        operation: HandleOutliersOperation,
        *,
        require_approval: bool,
    ) -> tuple[pd.DataFrame, CleaningChangeSummary, bool]:
        if require_approval and operation.method == "remove" and not operation.approved:
            raise DatasetServiceError(
                422, "Outlier removal requires explicit approval; set approved to true or choose capping."
            )
        if operation.columns is None:
            columns = [
                str(column)
                for column in frame.columns
                if is_numeric_dtype(frame[column].dtype) and not is_bool_dtype(frame[column].dtype)
            ]
        else:
            columns = self._select_columns(frame, operation.columns)
        if not columns:
            raise DatasetServiceError(422, "No numeric columns were selected for IQR outlier handling.")

        result = frame.copy(deep=True)
        removal_mask = pd.Series(False, index=result.index)
        affected_row_mask = pd.Series(False, index=result.index)
        outlier_count = 0
        changed_columns: list[str] = []
        boundaries: dict[str, dict[str, float | int]] = {}
        for column in columns:
            series = result[column]
            if not is_numeric_dtype(series.dtype) or is_bool_dtype(series.dtype):
                raise DatasetServiceError(422, f"Column {column!r} must be numeric for IQR outlier handling.")
            numeric = pd.to_numeric(series, errors="coerce").to_numpy(dtype="float64", na_value=np.nan)
            finite = numeric[np.isfinite(numeric)]
            if finite.size == 0:
                continue
            q1 = float(np.quantile(finite, 0.25))
            q3 = float(np.quantile(finite, 0.75))
            iqr = q3 - q1
            lower = q1 - operation.multiplier * iqr
            upper = q3 + operation.multiplier * iqr
            if not all(math.isfinite(value) for value in (q1, q3, iqr, lower, upper)):
                raise DatasetServiceError(422, f"Finite IQR boundaries could not be calculated for {column!r}.")
            mask = pd.Series((numeric < lower) | (numeric > upper), index=result.index)
            count = int(mask.sum())
            boundaries[column] = {"lower_bound": lower, "upper_bound": upper, "outlier_count": count}
            outlier_count += count
            if not count:
                continue
            changed_columns.append(column)
            affected_row_mask |= mask
            if operation.method == "remove":
                removal_mask |= mask
            else:
                result[column] = series.clip(lower=lower, upper=upper)

        removed_rows = int(removal_mask.sum())
        if operation.method == "remove":
            result = result.loc[~removal_mask].reset_index(drop=True)
        summary = CleaningChangeSummary(
            operation_type=operation.type,
            description=(
                f"Removed {removed_rows} row(s) containing {outlier_count} IQR outlier value(s)."
                if operation.method == "remove"
                else f"Capped {outlier_count} IQR outlier value(s) at calculated boundaries."
            ),
            affected_rows=removed_rows if operation.method == "remove" else int(affected_row_mask.sum()),
            affected_values=outlier_count,
            columns=changed_columns,
            details={
                "method": operation.method,
                "multiplier": operation.multiplier,
                "approved": operation.approved,
                "boundaries": boundaries,
            },
        )
        return result, summary, operation.method == "remove" and not operation.approved

    def _convert_numeric(
        self, frame: pd.DataFrame, operation: ConvertNumericOperation
    ) -> tuple[pd.DataFrame, CleaningChangeSummary]:
        columns = self._select_columns(frame, operation.columns)
        result = frame.copy(deep=True)
        changed_columns: list[str] = []
        changed_values = invalid_values = 0
        changed_rows = pd.Series(False, index=frame.index)
        for column in columns:
            before = result[column].copy()
            try:
                converted = pd.to_numeric(before, errors=operation.errors)
            except (TypeError, ValueError, OverflowError) as error:
                raise DatasetServiceError(
                    422, f"Column {column!r} contains values that cannot be converted to numeric."
                ) from error
            invalid = int((before.notna() & converted.isna()).sum())
            changed = self._changed_mask(before, converted)
            count = int(changed.sum())
            changed_rows |= changed
            if count:
                result[column] = converted
                changed_columns.append(column)
                changed_values += count
            invalid_values += invalid
        return result, CleaningChangeSummary(
            operation_type=operation.type,
            description=f"Converted {len(changed_columns)} column(s) to numeric values.",
            affected_rows=int(changed_rows.sum()),
            affected_values=changed_values,
            columns=changed_columns,
            details={"errors": operation.errors, "invalid_values_coerced": invalid_values},
        )

    def _convert_dates(
        self, frame: pd.DataFrame, operation: ConvertDateOperation
    ) -> tuple[pd.DataFrame, CleaningChangeSummary]:
        columns = self._select_columns(frame, operation.columns)
        result = frame.copy(deep=True)
        changed_columns: list[str] = []
        changed_values = invalid_values = 0
        changed_rows = pd.Series(False, index=frame.index)
        for column in columns:
            before = result[column].copy()
            try:
                converted = pd.to_datetime(
                    before,
                    errors=operation.errors,
                    format=operation.date_format or "mixed",
                    utc=True,
                ).dt.tz_localize(None)
            except (TypeError, ValueError, OverflowError) as error:
                raise DatasetServiceError(
                    422, f"Column {column!r} contains values that cannot be converted to dates."
                ) from error
            invalid = int((before.notna() & converted.isna()).sum())
            changed = self._changed_mask(before, converted)
            count = int(changed.sum())
            changed_rows |= changed
            if count:
                result[column] = converted
                changed_columns.append(column)
                changed_values += count
            invalid_values += invalid
        return result, CleaningChangeSummary(
            operation_type=operation.type,
            description=f"Converted {len(changed_columns)} column(s) to dates.",
            affected_rows=int(changed_rows.sum()),
            affected_values=changed_values,
            columns=changed_columns,
            details={
                "errors": operation.errors,
                "date_format": operation.date_format,
                "invalid_values_coerced": invalid_values,
            },
        )

    def _standardize_text(
        self, frame: pd.DataFrame, operation: StandardizeTextOperation
    ) -> tuple[pd.DataFrame, CleaningChangeSummary]:
        columns = self._select_columns(frame, operation.columns)
        result = frame.copy(deep=True)
        changed_columns: list[str] = []
        changed_values = 0
        changed_rows = pd.Series(False, index=frame.index)
        for column in columns:
            series = result[column]
            if not self._is_text_series(series):
                raise DatasetServiceError(422, f"Column {column!r} must contain categorical text values.")
            before = series.copy()
            if operation.case == "lower":
                converted = series.map(lambda value: value.lower() if isinstance(value, str) else value)
            elif operation.case == "upper":
                converted = series.map(lambda value: value.upper() if isinstance(value, str) else value)
            elif operation.case == "title":
                converted = series.map(lambda value: value.title() if isinstance(value, str) else value)
            else:
                converted = series
            changed = self._changed_mask(before, converted)
            count = int(changed.sum())
            changed_rows |= changed
            if count:
                result[column] = converted
                changed_columns.append(column)
                changed_values += count
        return result, CleaningChangeSummary(
            operation_type=operation.type,
            description=f"Standardized casing in {len(changed_columns)} text column(s).",
            affected_rows=int(changed_rows.sum()),
            affected_values=changed_values,
            columns=changed_columns,
            details={"case": operation.case},
        )

    def _trim_whitespace(
        self, frame: pd.DataFrame, operation: TrimWhitespaceOperation
    ) -> tuple[pd.DataFrame, CleaningChangeSummary]:
        columns = self._select_columns(frame, operation.columns)
        result = frame.copy(deep=True)
        changed_columns: list[str] = []
        changed_values = 0
        changed_rows = pd.Series(False, index=frame.index)
        for column in columns:
            series = result[column]
            if not self._is_text_series(series):
                if operation.columns is not None:
                    raise DatasetServiceError(422, f"Column {column!r} must contain text values to trim whitespace.")
                continue
            converted = series.map(lambda value: value.strip() if isinstance(value, str) else value)
            changed = self._changed_mask(series, converted)
            count = int(changed.sum())
            changed_rows |= changed
            if count:
                result[column] = converted
                changed_columns.append(column)
                changed_values += count
        return result, CleaningChangeSummary(
            operation_type=operation.type,
            description=f"Trimmed whitespace in {changed_values} value(s).",
            affected_rows=int(changed_rows.sum()),
            affected_values=changed_values,
            columns=changed_columns,
            details={"trimmed_values": changed_values},
        )

    @staticmethod
    def _select_columns(
        frame: pd.DataFrame,
        requested: list[str] | None,
        predicate: Callable[[pd.Series], bool] | None = None,
    ) -> list[str]:
        if requested is None:
            return [
                str(column)
                for column in frame.columns
                if predicate is None or predicate(frame[column])
            ]
        missing = [column for column in requested if column not in frame.columns]
        if missing:
            raise DatasetServiceError(422, f"Unknown column(s): {', '.join(missing)}.")
        return requested

    @staticmethod
    def _is_text_series(series: pd.Series) -> bool:
        if not (
            is_object_dtype(series.dtype)
            or is_string_dtype(series.dtype)
            or isinstance(series.dtype, pd.CategoricalDtype)
        ):
            return False
        return all(isinstance(value, str) for value in series.dropna().tolist())

    @staticmethod
    def _changed_mask(before: pd.Series, after: pd.Series) -> pd.Series:
        both_missing = before.isna() & after.isna()
        try:
            equal = before.eq(after).fillna(False)
        except (TypeError, ValueError):
            equal = pd.Series(False, index=before.index)
        return ~(both_missing | equal)

    @staticmethod
    def _record_modified(target: list[str], columns: list[str]) -> None:
        for column in columns:
            if column not in target:
                target.append(column)

    @staticmethod
    def _statistics(frame: pd.DataFrame) -> CleaningStatistics:
        try:
            memory = int(frame.memory_usage(index=True, deep=True).sum())
            duplicate_rows = int(frame.duplicated(keep="first").sum()) if len(frame.columns) else 0
            return CleaningStatistics(
                total_rows=len(frame),
                total_columns=len(frame.columns),
                missing_values=int(frame.isna().sum().sum()),
                duplicate_rows=duplicate_rows,
                memory_usage_bytes=max(memory, 0),
            )
        except Exception as error:
            logger.exception("Could not calculate cleaning statistics")
            raise DatasetServiceError(422, "Cleaning statistics could not be calculated for this dataset.") from error


cleaning_service = CleaningService()
