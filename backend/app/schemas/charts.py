"""Response models for deterministic chart recommendations."""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

ChartType = Literal["bar", "line", "pie", "donut", "histogram", "scatter", "heatmap"]
AxisDataType = Literal["category", "number", "date"]
Aggregation = Literal["sum", "average", "count", "percentage", "none"]
ChartDataValue = str | int | float | bool | None


class ChartAxisConfiguration(BaseModel):
    """A Recharts-friendly data key and semantic axis description."""

    model_config = ConfigDict(extra="forbid")

    data_key: str
    label: str
    data_type: AxisDataType
    aggregation: Aggregation = "none"


class ChartRecommendation(BaseModel):
    """One chart specification and its bounded, aggregated data."""

    model_config = ConfigDict(extra="forbid")

    chart_id: str
    title: str
    chart_type: ChartType
    explanation: str
    x_axis: ChartAxisConfiguration
    y_axis: list[ChartAxisConfiguration] = Field(min_length=1)
    source_columns: list[str]
    group_by: str | None = None
    sort_by: Literal["value", "category", "period", "bin", "none"] = "none"
    sort_order: Literal["asc", "desc"] = "asc"
    data: list[dict[str, ChartDataValue]]


class ChartRecommendationsResponse(BaseModel):
    """Chart recommendations for a stored dataset and optional analysis window."""

    model_config = ConfigDict(extra="forbid")

    dataset_id: str
    original_filename: str
    generated_at: datetime
    chart_count: int = Field(ge=0)
    charts: list[ChartRecommendation]
    applied_chart_types: list[ChartType] | None = None
    max_charts: int = Field(ge=1)
    max_categories: int = Field(ge=2)
    max_data_points: int = Field(ge=2)
    date_column: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    notes: list[str] = Field(default_factory=list)
