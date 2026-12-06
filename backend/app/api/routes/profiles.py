"""Dataset profiling endpoint."""

from fastapi import APIRouter, HTTPException

from app.schemas.profiles import DatasetProfileResponse
from app.services.errors import DatasetServiceError
from app.services.profiling_service import profiling_service

router = APIRouter(prefix="/datasets", tags=["dataset-profiles"])


@router.get(
    "/{dataset_id}/profile",
    response_model=DatasetProfileResponse,
    summary="Profile an uploaded dataset",
)
def profile_dataset(dataset_id: str) -> DatasetProfileResponse:
    """Return deterministic statistical and data-quality information for a dataset."""

    try:
        return profiling_service.profile(dataset_id)
    except DatasetServiceError as error:
        raise HTTPException(status_code=error.status_code, detail=error.message) from error
