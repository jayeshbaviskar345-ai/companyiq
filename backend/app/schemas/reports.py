"""Pydantic models for generated executive PDF reports."""

from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field


class ReportCreateRequest(BaseModel):
    """Optional analysis window used when generating a report."""

    model_config = ConfigDict(extra="forbid")

    date_column: str | None = Field(default=None, max_length=255)
    start_date: date | None = None
    end_date: date | None = None


class ReportMetadata(BaseModel):
    """Safe report metadata returned to clients without filesystem paths."""

    model_config = ConfigDict(extra="forbid")

    report_id: str
    dataset_id: str
    original_filename: str
    generated_at: datetime
    analysis_date: date
    file_size: int = Field(ge=1)
    report_type: str = "executive_pdf"


class ReportListResponse(BaseModel):
    """Reports generated for one dataset, newest first."""

    model_config = ConfigDict(extra="forbid")

    dataset_id: str
    total: int = Field(ge=0)
    items: list[ReportMetadata]
