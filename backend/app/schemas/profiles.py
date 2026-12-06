"""Pydantic response models for dataset profiling results."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.datasets import FileFormat

JsonScalar = str | int | float | bool | None


class NumericStatistics(BaseModel):
    """Descriptive statistics and IQR outlier summary for numeric columns."""

    non_null_numeric_count: int = Field(ge=0)
    mean: float | None = None
    median: float | None = None
    mode: float | None = None
    minimum: float | None = None
    maximum: float | None = None
    standard_deviation: float | None = None
    variance: float | None = None
    first_quartile: float | None = None
    third_quartile: float | None = None
    interquartile_range: float | None = None
    skewness: float | None = None
    outlier_count: int = Field(ge=0)
    outlier_lower_bound: float | None = None
    outlier_upper_bound: float | None = None


class ValueFrequency(BaseModel):
    """One category value and its observed frequency."""

    value: JsonScalar
    count: int = Field(ge=0)
    percentage: float = Field(ge=0, le=100)


class CategoricalStatistics(BaseModel):
    """Frequency and string-format analysis for categorical columns."""

    unique_category_count: int = Field(ge=0)
    empty_strings_count: int = Field(ge=0)
    inconsistent_formatting_count: int = Field(ge=0)
    most_frequent_values: list[JsonScalar]
    frequency_distribution: list[ValueFrequency] = Field(max_length=10)


class DateStatistics(BaseModel):
    """Date parsing coverage and observed date range."""

    earliest_date: str | None = None
    latest_date: str | None = None
    date_range_days: float | None = None
    invalid_date_count: int = Field(ge=0)
    missing_date_count: int = Field(ge=0)


class ColumnProfile(BaseModel):
    """Quality and statistical details for one dataset column."""

    column_name: str
    detected_data_type: Literal["numeric", "categorical", "date"]
    source_dtype: str
    non_null_count: int = Field(ge=0)
    missing_count: int = Field(ge=0)
    missing_percentage: float = Field(ge=0, le=100)
    unique_value_count: int = Field(ge=0)
    unique_percentage: float = Field(ge=0, le=100)
    duplicate_value_count: int = Field(ge=0)
    numeric_statistics: NumericStatistics | None = None
    categorical_statistics: CategoricalStatistics | None = None
    date_statistics: DateStatistics | None = None


class DatasetStatistics(BaseModel):
    """Dataset-wide dimensions, quality totals, and dtype counts."""

    total_rows: int = Field(ge=0)
    total_columns: int = Field(ge=0)
    total_missing_cells: int = Field(ge=0)
    missing_cell_percentage: float = Field(ge=0, le=100)
    total_duplicate_rows: int = Field(ge=0)
    memory_usage_bytes: int = Field(
        ge=0, description="Pandas deep memory usage, including the index."
    )
    numeric_columns: int = Field(ge=0)
    categorical_columns: int = Field(ge=0)
    date_columns: int = Field(ge=0)


class DataQualityWarning(BaseModel):
    """A calculation-backed data quality warning."""

    code: str
    severity: Literal["warning", "critical"] = "warning"
    message: str
    column_name: str | None = None
    affected_count: int | None = Field(default=None, ge=0)


class DatasetProfileResponse(BaseModel):
    """Structured profile for a stored dataset."""

    model_config = ConfigDict(extra="forbid")

    dataset_id: str
    original_filename: str
    file_format: FileFormat
    profiled_at: datetime
    statistics: DatasetStatistics
    columns: list[ColumnProfile]
    warnings: list[DataQualityWarning]
