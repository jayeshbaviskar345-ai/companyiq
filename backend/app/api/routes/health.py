"""Versioned health-check endpoint."""

from fastapi import APIRouter

from app.core.config import settings
from app.schemas.health import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse, summary="Check API health")
async def get_health() -> HealthResponse:
    """Return basic liveness and application version information."""

    return HealthResponse(
        application_name=settings.app_name,
        status="ok",
        version=settings.app_version,
    )
