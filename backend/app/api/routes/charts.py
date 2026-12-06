"""Dynamic chart recommendation endpoint."""

from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query

from app.schemas.charts import ChartRecommendationsResponse, ChartType
from app.services.chart_service import chart_recommendation_service
from app.services.errors import DatasetServiceError

router = APIRouter(prefix="/datasets", tags=["dataset-charts"])


@router.get(
    "/{dataset_id}/charts",
    response_model=ChartRecommendationsResponse,
    summary="Recommend charts for a dataset",
)
def recommend_dataset_charts(
    dataset_id: str,
    chart_types: Annotated[
        list[ChartType] | None,
        Query(description="Optional repeated chart-type filter, e.g. chart_types=bar&chart_types=line."),
    ] = None,
    max_charts: Annotated[int, Query(ge=1, le=30, description="Maximum chart recommendations returned.")] = 12,
    max_categories: Annotated[int, Query(ge=2, le=50, description="Maximum category bars per grouped chart.")] = 10,
    max_data_points: Annotated[int, Query(ge=2, le=500, description="Maximum observations or trend points per chart.")] = 500,
    sort_by: Annotated[
        Literal["value", "category"],
        Query(description="Sort grouped chart categories by aggregate value or category name."),
    ] = "value",
    sort_order: Annotated[
        Literal["asc", "desc"],
        Query(description="Sort direction for grouped chart categories."),
    ] = "desc",
    start_date: Annotated[date | None, Query(description="Inclusive start date filter; requires a detected date/time column.")] = None,
    end_date: Annotated[date | None, Query(description="Inclusive end date filter; requires a detected date/time column.")] = None,
    date_column: Annotated[str | None, Query(description="Detected date/time column used for filtering and line charts.")] = None,
) -> ChartRecommendationsResponse:
    """Return suitable chart families with bounded, chart-ready data."""

    try:
        return chart_recommendation_service.recommend(
            dataset_id,
            chart_types=chart_types,
            max_charts=max_charts,
            max_categories=max_categories,
            max_data_points=max_data_points,
            sort_by=sort_by,
            sort_order=sort_order,
            start_date=start_date,
            end_date=end_date,
            date_column=date_column,
        )
    except DatasetServiceError as error:
        raise HTTPException(status_code=error.status_code, detail=error.message) from error
