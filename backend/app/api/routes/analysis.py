"""Automated exploratory analysis endpoint."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query

from app.schemas.analysis import AutomatedEDAResponse
from app.services.analysis_service import analysis_service
from app.services.errors import DatasetServiceError

router = APIRouter(prefix="/datasets", tags=["dataset-analysis"])


@router.get(
    "/{dataset_id}/analysis",
    response_model=AutomatedEDAResponse,
    summary="Run automated exploratory data analysis",
)
def analyze_dataset(
    dataset_id: str,
    start_date: Annotated[date | None, Query(description="Inclusive start date filter; requires a detected date column.")] = None,
    end_date: Annotated[date | None, Query(description="Inclusive end date filter; requires a detected date column.")] = None,
    date_column: Annotated[str | None, Query(description="Detected date/time column used for filtering and trends.")] = None,
    top_categories: Annotated[int, Query(ge=1, le=50, description="Top values returned per categorical column.")] = 10,
    max_trend_series: Annotated[int, Query(ge=1, le=50, description="Maximum chart-ready time-series returned.")] = 10,
    max_trend_points: Annotated[int, Query(ge=1, le=500, description="Maximum latest time buckets returned per series.")] = 100,
    max_correlations: Annotated[int, Query(ge=1, le=200, description="Maximum correlation pairs returned.")] = 50,
    max_correlation_columns: Annotated[int, Query(ge=2, le=50, description="Maximum numeric measures included in correlation analysis.")] = 20,
    max_kpis: Annotated[int, Query(ge=1, le=100, description="Maximum calculated KPIs returned.")] = 30,
) -> AutomatedEDAResponse:
    """Return calculated column roles, descriptive statistics, KPIs, trends, and patterns."""

    try:
        return analysis_service.analyze(
            dataset_id,
            start_date=start_date,
            end_date=end_date,
            date_column=date_column,
            top_categories=top_categories,
            max_trend_series=max_trend_series,
            max_trend_points=max_trend_points,
            max_correlations=max_correlations,
            max_correlation_columns=max_correlation_columns,
            max_kpis=max_kpis,
        )
    except DatasetServiceError as error:
        raise HTTPException(status_code=error.status_code, detail=error.message) from error
