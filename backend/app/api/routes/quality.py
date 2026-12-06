"""Dataset data-quality endpoint."""

from fastapi import APIRouter, HTTPException

from app.schemas.quality import DataQualityResponse
from app.services.errors import DatasetServiceError
from app.services.quality_service import quality_service

router = APIRouter(prefix="/datasets", tags=["dataset-quality"])


@router.get(
    "/{dataset_id}/quality",
    response_model=DataQualityResponse,
    summary="Calculate data quality scores and issues",
)
def assess_dataset_quality(dataset_id: str) -> DataQualityResponse:
    """Return dimension scores, actionable issues, and cleaning comparison where available."""

    try:
        return quality_service.assess(dataset_id)
    except DatasetServiceError as error:
        raise HTTPException(status_code=error.status_code, detail=error.message) from error
