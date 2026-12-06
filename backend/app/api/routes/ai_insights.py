"""Gemini interpretation endpoint for deterministic dataset analytics."""

from fastapi import APIRouter, HTTPException

from app.schemas.ai_insights import AIInsightsResponse
from app.services.ai_insights_service import ai_insights_service
from app.services.errors import DatasetServiceError

router = APIRouter(prefix="/datasets", tags=["dataset-ai-insights"])


@router.post(
    "/{dataset_id}/ai-insights",
    response_model=AIInsightsResponse,
    summary="Generate evidence-grounded AI business insights",
    description=(
        "Interpret existing deterministic CompanyIQ analytics with Gemini. All returned numerical "
        "supporting metrics are copied from CompanyIQ calculations; generated prose cites evidence IDs."
    ),
)
def post_ai_insights(dataset_id: str) -> AIInsightsResponse:
    """Return validated Gemini explanations grounded in existing backend analytics."""

    try:
        return ai_insights_service.generate(dataset_id)
    except DatasetServiceError as error:
        raise HTTPException(status_code=error.status_code, detail=error.message) from error
