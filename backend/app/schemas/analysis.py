"""Response models for deterministic automated EDA and KPI analysis."""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.quality import QualitySnapshot

JsonScalar = bool | int | float | str | None


class ColumnClassification(BaseModel):
    """Inferred storage type and analytic role for one source column."""

    model_config = ConfigDict(extra="forbid")

    column_name: str
    data_type: Literal["numeric", "categorical", "datetime", "boolean", "other"]
    role: Literal["measure", "dimension", "time", "identifier", "unclassified"]
    possible_measure: bool
    possible_dimension: bool
    confidence: float = Field(ge=0, le=1)
    reason: str
    non_null_count: int = Field(ge=0)
    unique_value_count: int = Field(ge=0)


class DatasetClassification(BaseModel):
    """High-level dataset category and the classified analytic columns."""

    model_config = ConfigDict(extra="forbid")

    likely_category: Literal["sales", "finance", "hr", "operations", "marketing", "general"]
    category_confidence: float = Field(ge=0, le=1)
    category_evidence: list[str] = Field(default_factory=list)
    measure_columns: list[str] = Field(default_factory=list)
    dimension_columns: list[str] = Field(default_factory=list)
    identifier_columns: list[str] = Field(default_factory=list)
    time_columns: list[str] = Field(default_factory=list)
    columns: list[ColumnClassification]


class AnalysisScope(BaseModel):
    """Original and filtered row counts, including the selected time range."""

    model_config = ConfigDict(extra="forbid")

    total_rows: int = Field(ge=0)
    analyzed_rows: int = Field(ge=0)
    total_columns: int = Field(ge=0)
    date_column: str | None = None
    start_date: date | None = None
    end_date: date | None = None


class NumericDistribution(BaseModel):
    """Finite numeric summary for a selected column."""

    model_config = ConfigDict(extra="forbid")

    column_name: str
    count: int = Field(ge=0)
    missing_count: int = Field(ge=0)
    invalid_value_count: int = Field(ge=0)
    non_finite_count: int = Field(ge=0)
    mean: float | None = None
    median: float | None = None
    minimum: float | None = None
    maximum: float | None = None
    standard_deviation: float | None = None
    first_quartile: float | None = None
    third_quartile: float | None = None
    skewness: float | None = None
    outlier_count: int = Field(ge=0)


class CategoryValue(BaseModel):
    """Category frequency suitable for bar or pie chart input."""

    model_config = ConfigDict(extra="forbid")

    value: JsonScalar
    count: int = Field(ge=0)
    percentage: float = Field(ge=0, le=100)


class CategoricalDistribution(BaseModel):
    """Top observed values for a categorical column."""

    model_config = ConfigDict(extra="forbid")

    column_name: str
    count: int = Field(ge=0)
    unique_count: int = Field(ge=0)
    top_values: list[CategoryValue]


class KPI(BaseModel):
    """A calculated KPI with reproducible definition and source columns."""

    model_config = ConfigDict(extra="forbid")

    name: str
    value: float | int
    unit: str | None = None
    formula: str
    source_columns: list[str]
    explanation: str
    kind: Literal["business", "descriptive"]


class UnavailableKPI(BaseModel):
    """A useful metric that could not be safely calculated from available columns."""

    model_config = ConfigDict(extra="forbid")

    name: str
    reason: str
    required_columns: list[str] = Field(default_factory=list)


class TrendPoint(BaseModel):
    """One chart-ready value in an aggregated time series."""

    model_config = ConfigDict(extra="forbid")

    period: str
    value: float


class TimeTrend(BaseModel):
    """Aggregated chart data and optional last-period comparison."""

    model_config = ConfigDict(extra="forbid")

    time_column: str
    metric_column: str
    aggregation: Literal["sum", "mean", "count"]
    frequency: Literal["day", "week", "month", "quarter", "year"]
    points: list[TrendPoint]
    latest_change_percent: float | None = None


class CorrelationPair(BaseModel):
    """Pearson correlation for a pair of numeric columns."""

    model_config = ConfigDict(extra="forbid")

    left_column: str
    right_column: str
    coefficient: float = Field(ge=-1, le=1)
    pair_count: int = Field(ge=2)


class PatternFinding(BaseModel):
    """A transparent, calculation-backed trend or distribution observation."""

    model_config = ConfigDict(extra="forbid")

    code: str
    title: str
    explanation: str
    source_columns: list[str]
    metrics: dict[str, JsonScalar] = Field(default_factory=dict)


class AutomatedEDAResponse(BaseModel):
    """Full deterministic analysis response for one stored dataset."""

    model_config = ConfigDict(extra="forbid")

    dataset_id: str
    original_filename: str
    file_format: str
    analyzed_at: datetime
    scope: AnalysisScope
    classification: DatasetClassification
    numeric_distributions: list[NumericDistribution]
    categorical_distributions: list[CategoricalDistribution]
    kpis: list[KPI]
    unavailable_kpis: list[UnavailableKPI]
    time_trends: list[TimeTrend]
    correlations: list[CorrelationPair]
    patterns: list[PatternFinding]
    data_quality_summary: QualitySnapshot
    analysis_notes: list[str] = Field(default_factory=list)
