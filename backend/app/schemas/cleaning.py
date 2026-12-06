"""Request and response schemas for deterministic dataset cleaning."""

from __future__ import annotations

import math
from datetime import datetime
from typing import Annotated, Any, Literal, Union

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.datasets import DatasetMetadata

CleaningScalar = str | int | float | bool | None


def _validate_columns(value: list[str] | None) -> list[str] | None:
    if value is None:
        return None
    if not value:
        raise ValueError("Select at least one column or omit the field for compatible columns.")
    if any(not column.strip() for column in value):
        raise ValueError("Column names must not be blank.")
    if len(set(value)) != len(value):
        raise ValueError("A column may be selected only once per operation.")
    return value


class CleaningOperationBase(BaseModel):
    """Shared strict validation for operation column selections."""

    model_config = ConfigDict(extra="forbid")

    columns: list[str] | None = Field(default=None, min_length=1)

    @field_validator("columns")
    @classmethod
    def validate_columns(cls, value: list[str] | None) -> list[str] | None:
        return _validate_columns(value)


class DropMissingOperation(CleaningOperationBase):
    type: Literal["drop_missing"]


class FillMissingOperation(CleaningOperationBase):
    type: Literal["fill_missing"]
    strategy: Literal["mean", "median", "mode", "custom"]
    replacement_value: CleaningScalar = None

    @model_validator(mode="after")
    def validate_replacement_value(self) -> FillMissingOperation:
        if self.strategy == "custom" and self.replacement_value is None:
            raise ValueError("replacement_value is required for the custom strategy.")
        if self.strategy != "custom" and self.replacement_value is not None:
            raise ValueError("replacement_value is only valid for the custom strategy.")
        return self

    @field_validator("replacement_value")
    @classmethod
    def validate_finite_replacement(cls, value: CleaningScalar) -> CleaningScalar:
        if isinstance(value, float) and not math.isfinite(value):
            raise ValueError("replacement_value must be finite.")
        return value


class DropDuplicatesOperation(CleaningOperationBase):
    type: Literal["drop_duplicates"]
    keep: Literal["first", "last", "none"] = "first"


class DetectDuplicatesOperation(CleaningOperationBase):
    type: Literal["detect_duplicates"]
    keep: Literal["first", "last", "none"] = "first"


class HandleOutliersOperation(CleaningOperationBase):
    type: Literal["handle_outliers"]
    method: Literal["remove", "cap"]
    multiplier: float = Field(default=1.5, gt=0, le=10)
    approved: bool = False


class ConvertNumericOperation(CleaningOperationBase):
    type: Literal["convert_numeric"]
    columns: list[str] = Field(min_length=1)
    errors: Literal["coerce", "raise"] = "coerce"


class ConvertDateOperation(CleaningOperationBase):
    type: Literal["convert_date"]
    columns: list[str] = Field(min_length=1)
    errors: Literal["coerce", "raise"] = "coerce"
    date_format: str | None = Field(default=None, max_length=64)


class StandardizeTextOperation(CleaningOperationBase):
    type: Literal["standardize_text"]
    columns: list[str] = Field(min_length=1)
    case: Literal["lower", "upper", "title", "preserve"] = "lower"


class TrimWhitespaceOperation(CleaningOperationBase):
    type: Literal["trim_whitespace"]


CleaningOperation = Annotated[
    Union[
        DropMissingOperation,
        FillMissingOperation,
        DetectDuplicatesOperation,
        DropDuplicatesOperation,
        HandleOutliersOperation,
        ConvertNumericOperation,
        ConvertDateOperation,
        StandardizeTextOperation,
        TrimWhitespaceOperation,
    ],
    Field(discriminator="type"),
]


class CleaningRequest(BaseModel):
    """Ordered operations selected for preview or explicit application."""

    model_config = ConfigDict(extra="forbid")

    operations: list[CleaningOperation] = Field(min_length=1, max_length=20)


class CleaningChangeSummary(BaseModel):
    """A human-readable, calculation-backed operation result."""

    operation_type: str
    description: str
    affected_rows: int = Field(ge=0)
    affected_values: int = Field(ge=0)
    columns: list[str]
    details: dict[str, Any] = Field(default_factory=dict)


class CleaningStatistics(BaseModel):
    """Small before/after statistics for a cleaning run."""

    total_rows: int = Field(ge=0)
    total_columns: int = Field(ge=0)
    missing_values: int = Field(ge=0)
    duplicate_rows: int = Field(ge=0)
    memory_usage_bytes: int = Field(ge=0)


class CleaningPreviewResponse(BaseModel):
    """Non-persistent projection for the selected cleaning operations."""

    dataset_id: str
    original_rows: int = Field(ge=0)
    projected_rows: int = Field(ge=0)
    original_missing_values: int = Field(ge=0)
    projected_missing_values: int = Field(ge=0)
    duplicate_records_affected: int = Field(ge=0)
    outliers_affected: int = Field(ge=0)
    columns_modified: list[str]
    requires_outlier_removal_approval: bool
    before_statistics: CleaningStatistics
    projected_statistics: CleaningStatistics
    proposed_changes: list[CleaningChangeSummary]


class CleaningHistoryEntry(BaseModel):
    """Persisted lineage and operations for one cleaned dataset version."""

    run_id: str
    root_dataset_id: str
    input_dataset_id: str
    cleaned_dataset_id: str
    version_number: int = Field(ge=1)
    created_at: datetime
    operations: list[dict[str, object]]
    summary: list[CleaningChangeSummary]
    before_statistics: CleaningStatistics
    after_statistics: CleaningStatistics


class CleaningApplyResponse(BaseModel):
    """Created cleaned dataset version and the available cleaning history."""

    source_dataset_id: str
    root_dataset_id: str
    cleaned_dataset_id: str
    version_number: int = Field(ge=1)
    cleaned_dataset: DatasetMetadata
    cleaning_history: list[CleaningHistoryEntry]
    before_statistics: CleaningStatistics
    after_statistics: CleaningStatistics
    summary: list[CleaningChangeSummary]


class CleaningHistoryResponse(BaseModel):
    """Durable cleaning history for one dataset lineage."""

    dataset_id: str
    root_dataset_id: str
    cleaning_history: list[CleaningHistoryEntry]
