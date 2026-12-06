"""Dataset lifecycle endpoints; parsing and persistence live in DatasetService."""

from typing import Annotated

from fastapi import APIRouter, File, HTTPException, Query, UploadFile, status

from app.schemas.datasets import DatasetListResponse, DatasetMetadata, DatasetPreviewResponse
from app.services.dataset_service import dataset_service
from app.services.errors import DatasetServiceError

router = APIRouter(prefix="/datasets", tags=["datasets"])


@router.post(
    "/upload",
    response_model=DatasetMetadata,
    status_code=status.HTTP_201_CREATED,
    summary="Upload a CSV or Excel dataset",
)
def upload_dataset(file: Annotated[UploadFile, File(description="CSV, XLSX, or XLS dataset")]) -> DatasetMetadata:
    """Validate and persist one dataset without trusting its filename."""

    try:
        return dataset_service.upload(file.file, file.filename, file.content_type)
    except DatasetServiceError as error:
        raise HTTPException(status_code=error.status_code, detail=error.message) from error
    finally:
        file.file.close()


@router.get("", response_model=DatasetListResponse, summary="List uploaded datasets")
def list_datasets() -> DatasetListResponse:
    """Return metadata for datasets in the local development repository."""

    return dataset_service.list_datasets()


@router.get(
    "/{dataset_id}/preview",
    response_model=DatasetPreviewResponse,
    summary="Preview dataset rows",
)
def preview_dataset(
    dataset_id: str,
    limit: Annotated[int, Query(ge=1, le=1000)] = 10,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> DatasetPreviewResponse:
    """Return a bounded page of data and its metadata."""

    try:
        return dataset_service.preview(dataset_id, limit, offset)
    except DatasetServiceError as error:
        raise HTTPException(status_code=error.status_code, detail=error.message) from error


@router.delete(
    "/{dataset_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete an uploaded dataset",
)
def delete_dataset(dataset_id: str) -> None:
    """Remove one dataset's local file and associated metadata."""

    try:
        dataset_service.delete(dataset_id)
    except DatasetServiceError as error:
        raise HTTPException(status_code=error.status_code, detail=error.message) from error
