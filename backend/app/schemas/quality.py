"""Pydantic models for deterministic dataset quality assessments."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


QualityLevel = Literal["Excellent", "Good", "Fair", "Poor"]
IssueSeverity = Literal["Critical", "High", "Medium", "Low"]
QualityDimensionName = Literal[
    "completeness",
    "uniqueness",
    "validity",
    "consistency",
    "accuracy_indicator",
]
QualityMetric = bool | int | float | str | None


class QualityDimensionScore(BaseModel):
    """A single dimension's bounded score and transparent calculation inputs."""

    model_config = ConfigDict(extra="forbid")

    score: float = Field(ge=0, le=100)
    explanation: str
    metrics: dict[str, QualityMetric] = Field(default_factory=dict)


class QualityDimensions(BaseModel):
    """Five equally weighted dimensions used in the overall score."""

    model_config = ConfigDict(extra="forbid")

    completeness: QualityDimensionScore
    uniqueness: QualityDimensionScore
    validity: QualityDimensionScore
    consistency: QualityDimensionScore
    accuracy_indicator: QualityDimensionScore


class QualityStatistics(BaseModel):
    """Dataset-level counts used by the quality assessment."""

    model_config = ConfigDict(extra="forbid")

    total_rows: int = Field(ge=0)
    total_columns: int = Field(ge=0)
    total_cells: int = Field(ge=0)
    missing_values: int = Field(ge=0, description="Nulls plus empty or whitespace-only text cells.")
    duplicate_rows: int = Field(ge=0)
    duplicate_values: int = Field(ge=0)
    invalid_values: int = Field(ge=0)
    inconsistent_values: int = Field(ge=0)
    potential_outlier_values: int = Field(ge=0)
    memory_usage_bytes: int = Field(ge=0)


class QualityIssue(BaseModel):
    """A detected, column-attributed quality issue and suggested action."""

    model_config = ConfigDict(extra="forbid")

    code: str
    dimension: QualityDimensionName
    severity: IssueSeverity
    message: str
    recommendation: str
    columns: list[str] = Field(default_factory=list)
    affected_count: int = Field(ge=0)
    affected_percentage: float | None = Field(default=None, ge=0, le=100)
    metrics: dict[str, QualityMetric] = Field(default_factory=dict)


class QualitySnapshot(BaseModel):
    """Dimension scores for one side of a cleaning comparison."""

    model_config = ConfigDict(extra="forbid")

    dataset_id: str
    quality_score: float = Field(ge=0, le=100)
    quality_level: QualityLevel
    dimensions: QualityDimensions


class CleaningQualityComparison(BaseModel):
    """Measured quality scores immediately before and after a saved cleaning run."""

    model_config = ConfigDict(extra="forbid")

    cleaning_run_id: str
    version_number: int = Field(ge=1)
    before: QualitySnapshot
    after: QualitySnapshot
    score_delta: float
    explanation: str


class DataQualityResponse(BaseModel):
    """Full deterministic quality report for a stored dataset version."""

    model_config = ConfigDict(extra="forbid")

    dataset_id: str
    original_filename: str
    file_format: str
    evaluated_at: datetime
    quality_score: float = Field(ge=0, le=100)
    quality_level: QualityLevel
    scoring_method: str
    dimensions: QualityDimensions
    statistics: QualityStatistics
    issues: list[QualityIssue]
    affected_columns: list[str]
    accuracy_disclaimer: str
    cleaning_comparison: CleaningQualityComparison | None = None
    comparison_note: str | None = None
