"""Executive PDF report endpoints."""

from fastapi import APIRouter, HTTPException, Response
from fastapi.responses import FileResponse

from app.schemas.reports import ReportCreateRequest, ReportListResponse, ReportMetadata
from app.services.errors import DatasetServiceError
from app.services.report_service import report_service

router = APIRouter(prefix="/datasets", tags=["dataset-reports"])


@router.post(
    "/{dataset_id}/reports",
    response_model=ReportMetadata,
    status_code=201,
    summary="Generate an executive PDF report",
)
def create_report(dataset_id: str, request: ReportCreateRequest) -> ReportMetadata:
    try:
        return report_service.create(dataset_id, request)
    except DatasetServiceError as error:
        raise HTTPException(status_code=error.status_code, detail=error.message) from error


@router.get(
    "/{dataset_id}/reports",
    response_model=ReportListResponse,
    summary="List generated reports for a dataset",
)
def list_reports(dataset_id: str) -> ReportListResponse:
    try:
        return report_service.list(dataset_id)
    except DatasetServiceError as error:
        raise HTTPException(status_code=error.status_code, detail=error.message) from error


@router.get(
    "/{dataset_id}/reports/{report_id}/download",
    response_class=FileResponse,
    summary="Download an executive PDF report",
)
def download_report(dataset_id: str, report_id: str) -> FileResponse:
    try:
        metadata, path = report_service.get_file(dataset_id, report_id)
        return FileResponse(
            path,
            media_type="application/pdf",
            filename=f"CompanyIQ_{metadata.original_filename.rsplit('.', 1)[0]}_{metadata.report_id[:8]}.pdf",
        )
    except DatasetServiceError as error:
        raise HTTPException(status_code=error.status_code, detail=error.message) from error


@router.delete(
    "/{dataset_id}/reports/{report_id}",
    status_code=204,
    summary="Delete a generated report",
)
def delete_report(dataset_id: str, report_id: str) -> Response:
    try:
        report_service.delete(dataset_id, report_id)
    except DatasetServiceError as error:
        raise HTTPException(status_code=error.status_code, detail=error.message) from error
    return Response(status_code=204)
