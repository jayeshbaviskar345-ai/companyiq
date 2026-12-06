"""Business intelligence endpoint for deterministic, ranked dataset findings."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query

from app.schemas.business_insights import BusinessInsightsResponse
from app.services.business_intelligence_service import business_intelligence_service
from app.services.errors import DatasetServiceError

router = APIRouter(prefix="/datasets", tags=["dataset-business-intelligence"])


@router.get(
    "/{dataset_id}/business-insights",
    response_model=BusinessInsightsResponse,
    summary="Generate deterministic business insights",
)
def get_business_insights(
    dataset_id: str,
    start_date: Annotated[date | None, Query(description="Inclusive start date; requires a detected date/time column.")] = None,
    end_date: Annotated[date | None, Query(description="Inclusive end date; requires a detected date/time column.")] = None,
    date_column: Annotated[str | None, Query(description="Detected date/time column used for period comparisons.")] = None,
    max_findings: Annotated[int, Query(ge=1, le=50, description="Maximum ranked findings returned.")] = 20,
) -> BusinessInsightsResponse:
    """Return evidence-ranked findings derived from existing EDA, quality, and chart services."""

    try:
        return business_intelligence_service.generate(
            dataset_id,
            start_date=start_date,
            end_date=end_date,
            date_column=date_column,
            max_findings=max_findings,
        )
    except DatasetServiceError as error:
        raise HTTPException(status_code=error.status_code, detail=error.message) from error
