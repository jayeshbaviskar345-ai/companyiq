"""Dataset cleaning API endpoints; transformations live in CleaningService."""

from fastapi import APIRouter, HTTPException

from app.schemas.cleaning import (
    CleaningApplyResponse,
    CleaningHistoryResponse,
    CleaningPreviewResponse,
    CleaningRequest,
)
from app.services.cleaning_service import cleaning_service
from app.services.errors import DatasetServiceError

router = APIRouter(prefix="/datasets", tags=["dataset-cleaning"])


@router.post(
    "/{dataset_id}/clean/preview",
    response_model=CleaningPreviewResponse,
    summary="Preview proposed cleaning operations",
)
def preview_cleaning(dataset_id: str, request: CleaningRequest) -> CleaningPreviewResponse:
    """Project selected cleaning changes without writing a dataset or history."""

    try:
        return cleaning_service.preview(dataset_id, request)
    except DatasetServiceError as error:
        raise HTTPException(status_code=error.status_code, detail=error.message) from error


@router.post(
    "/{dataset_id}/clean/apply",
    response_model=CleaningApplyResponse,
    status_code=201,
    summary="Apply cleaning operations as a new dataset version",
)
def apply_cleaning(dataset_id: str, request: CleaningRequest) -> CleaningApplyResponse:
    """Persist selected operations in a new dataset version, preserving the input."""

    try:
        return cleaning_service.apply(dataset_id, request)
    except DatasetServiceError as error:
        raise HTTPException(status_code=error.status_code, detail=error.message) from error


@router.get(
    "/{dataset_id}/clean/history",
    response_model=CleaningHistoryResponse,
    summary="Get cleaning history for a dataset lineage",
)
def get_cleaning_history(dataset_id: str) -> CleaningHistoryResponse:
    """Return saved cleaning runs for the source dataset and its versions."""

    try:
        return cleaning_service.history(dataset_id)
    except DatasetServiceError as error:
        raise HTTPException(status_code=error.status_code, detail=error.message) from error
