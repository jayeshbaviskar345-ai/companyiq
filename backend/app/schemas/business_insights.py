"""Response models for deterministic business intelligence findings."""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.analysis import DatasetClassification

FindingCategory = Literal["Performance", "Risk", "Opportunity", "Trend", "Anomaly"]
FindingSeverity = Literal["Critical", "High", "Medium", "Low"]
InsightValue = bool | int | float | str | None


class BusinessInsightScope(BaseModel):
    """Dataset and temporal scope for the generated findings."""

    model_config = ConfigDict(extra="forbid")

    total_rows: int = Field(ge=0)
    analyzed_rows: int = Field(ge=0)
    total_columns: int = Field(ge=0)
    date_column: str | None = None
    start_date: date | None = None
    end_date: date | None = None


class BusinessFinding(BaseModel):
    """One ranked, calculation-backed business observation and action."""

    model_config = ConfigDict(extra="forbid")

    finding_id: str
    title: str
    category: FindingCategory
    severity: FindingSeverity
    importance_score: float = Field(ge=0, le=100)
    evidence_strength: float = Field(ge=0, le=1)
    explanation: str
    supporting_metric: str
    metric_value: InsightValue
    metric_unit: str | None = None
    source_columns: list[str] = Field(default_factory=list)
    suggested_action: str
    evidence: dict[str, InsightValue] = Field(default_factory=dict)


class BusinessQualityContext(BaseModel):
    """Relevant quality summary reused from the deterministic quality engine."""

    model_config = ConfigDict(extra="forbid")

    quality_score: float = Field(ge=0, le=100)
    quality_level: Literal["Excellent", "Good", "Fair", "Poor"]
    issue_count: int = Field(ge=0)
    high_priority_issue_count: int = Field(ge=0)
    scope_note: str


class BusinessCleaningContext(BaseModel):
    """Cleaning lineage relevant to the analyzed dataset version."""

    model_config = ConfigDict(extra="forbid")

    has_cleaning_history: bool
    latest_version: int | None = Field(default=None, ge=1)
    latest_cleaned_dataset_id: str | None = None
    note: str


class BusinessInsightsResponse(BaseModel):
    """Structured, JSON-safe deterministic insights for one stored dataset."""

    model_config = ConfigDict(extra="forbid")

    dataset_id: str
    original_filename: str
    generated_at: datetime
    scope: BusinessInsightScope
    likely_dataset_category: Literal["sales", "finance", "hr", "operations", "marketing", "general"]
    classification: DatasetClassification
    finding_count: int = Field(ge=0)
    findings: list[BusinessFinding]
    quality_context: BusinessQualityContext
    cleaning_context: BusinessCleaningContext
    limitations: list[str] = Field(default_factory=list)
