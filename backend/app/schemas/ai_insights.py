"""Strict Pydantic schemas for evidence-grounded Gemini business insights."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.analysis import JsonScalar

InsightCategory = Literal["strength", "weakness", "risk", "opportunity", "trend", "anomaly"]
Priority = Literal["high", "medium", "low"]
EvidenceKind = Literal[
    "overview",
    "quality",
    "quality_issue",
    "kpi",
    "trend",
    "distribution",
    "pattern",
    "business_finding",
    "column",
    "limitation",
]


class EvidenceLinkedText(BaseModel):
    """Generated prose that must cite one or more supplied evidence IDs."""

    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=2000)
    evidence_ids: list[str] = Field(min_length=1, max_length=10)


class KPIInterpretationDraft(BaseModel):
    """Interpretation for a KPI already calculated by CompanyIQ."""

    model_config = ConfigDict(extra="forbid")

    kpi_id: str
    interpretation: str = Field(min_length=1, max_length=1200)
    evidence_ids: list[str] = Field(min_length=1, max_length=5)


class AIInsightFindingDraft(BaseModel):
    """AI explanation of one or more deterministic observations."""

    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=180)
    category: InsightCategory
    priority: Priority
    observed_fact: str = Field(min_length=1, max_length=1200)
    possible_explanation: str | None = Field(default=None, max_length=1200)
    evidence_ids: list[str] = Field(min_length=1, max_length=8)


class AIRecommendationDraft(BaseModel):
    """Practical action backed by one or more supplied evidence records."""

    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=180)
    priority: Priority
    action: str = Field(min_length=1, max_length=1200)
    rationale: str = Field(min_length=1, max_length=1200)
    evidence_ids: list[str] = Field(min_length=1, max_length=8)


class AIInsightsDraft(BaseModel):
    """Gemini output schema; numeric facts stay in deterministic evidence records."""

    model_config = ConfigDict(extra="forbid")

    executive_summary: EvidenceLinkedText
    business_performance: EvidenceLinkedText
    kpi_interpretations: list[KPIInterpretationDraft] = Field(max_length=30)
    findings: list[AIInsightFindingDraft] = Field(max_length=12)
    recommendations: list[AIRecommendationDraft] = Field(max_length=8)


class AIInsightEvidence(BaseModel):
    """Verified numeric or categorical result copied from existing engines."""

    model_config = ConfigDict(extra="forbid")

    evidence_id: str
    kind: EvidenceKind
    label: str
    value: JsonScalar = None
    unit: str | None = None
    source_columns: list[str] = Field(default_factory=list)
    details: dict[str, JsonScalar] = Field(default_factory=dict)
    description: str | None = None


class AIKPIInterpretation(BaseModel):
    """Validated interpretation tied to a deterministic KPI and evidence."""

    model_config = ConfigDict(extra="forbid")

    kpi_id: str
    interpretation: str
    evidence_ids: list[str]


class AIInsightFinding(BaseModel):
    """Validated insight; supporting metrics are resolved from trusted evidence."""

    model_config = ConfigDict(extra="forbid")

    title: str
    category: InsightCategory
    priority: Priority
    observed_fact: str
    possible_explanation: str | None = None
    evidence_ids: list[str]


class AIRecommendation(BaseModel):
    """Validated recommendation linked to existing calculated evidence."""

    model_config = ConfigDict(extra="forbid")

    title: str
    priority: Priority
    action: str
    rationale: str
    evidence_ids: list[str]


class AIInsightsResponse(BaseModel):
    """Final response with generated prose and deterministic supporting values."""

    model_config = ConfigDict(extra="forbid")

    dataset_id: str
    original_filename: str
    generated_at: datetime
    model: str
    likely_dataset_category: str
    executive_summary: EvidenceLinkedText
    business_performance: EvidenceLinkedText
    kpi_interpretations: list[AIKPIInterpretation]
    findings: list[AIInsightFinding]
    recommendations: list[AIRecommendation]
    supporting_metrics: list[AIInsightEvidence]
    limitations: list[str] = Field(default_factory=list)
