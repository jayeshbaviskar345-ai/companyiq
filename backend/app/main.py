"""CompanyIQ FastAPI application entry point."""

from __future__ import annotations

import logging
from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.routes.chat import router as chat_router
from app.api.routes.ai_insights import router as ai_insights_router
from app.api.routes.analysis import router as analysis_router
from app.api.routes.business_insights import router as business_insights_router
from app.api.routes.charts import router as charts_router
from app.api.routes.cleaning import router as cleaning_router
from app.api.routes.datasets import router as datasets_router
from app.api.routes.health import router as health_router
from app.api.routes.profiles import router as profiles_router
from app.api.routes.quality import router as quality_router
from app.api.routes.reports import router as reports_router
from app.core.config import settings
from app.core.logging_config import configure_logging
from app.schemas.errors import ErrorResponse

configure_logging()
logger = logging.getLogger(__name__)

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "CompanyIQ API for dataset ingestion, deterministic profiling, versioned cleaning, data quality, automated EDA, dynamic chart recommendations, ranked business insights, and evidence-grounded Gemini interpretation."
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

app.include_router(health_router, prefix=settings.api_v1_prefix)
app.include_router(datasets_router, prefix=settings.api_v1_prefix)
app.include_router(profiles_router, prefix=settings.api_v1_prefix)
app.include_router(cleaning_router, prefix=settings.api_v1_prefix)
app.include_router(quality_router, prefix=settings.api_v1_prefix)
app.include_router(analysis_router, prefix=settings.api_v1_prefix)
app.include_router(charts_router, prefix=settings.api_v1_prefix)
app.include_router(business_insights_router, prefix=settings.api_v1_prefix)
app.include_router(ai_insights_router, prefix=settings.api_v1_prefix)
app.include_router(chat_router, prefix=settings.api_v1_prefix)
app.include_router(reports_router, prefix=settings.api_v1_prefix)


@app.exception_handler(StarletteHTTPException)
async def handle_http_exception(
    request: Request, exception: StarletteHTTPException
) -> JSONResponse:
    """Return a consistent JSON envelope for expected HTTP errors."""

    message = str(exception.detail)
    payload = ErrorResponse(
        error="http_error",
        message=message,
        status_code=exception.status_code,
    )
    return JSONResponse(
        status_code=exception.status_code,
        content=jsonable_encoder(payload),
        headers=exception.headers,
    )


@app.exception_handler(RequestValidationError)
async def handle_validation_exception(
    request: Request, exception: RequestValidationError
) -> JSONResponse:
    """Log validation failures and return a stable 422 response shape."""

    logger.info("Request validation failed for %s %s", request.method, request.url.path)
    payload = ErrorResponse(
        error="validation_error",
        message="The request did not match the expected schema.",
        status_code=422,
    )
    return JSONResponse(status_code=422, content=jsonable_encoder(payload))


@app.exception_handler(Exception)
async def handle_unexpected_exception(request: Request, exception: Exception) -> JSONResponse:
    """Log unexpected failures and avoid returning internal exception details."""

    logger.exception("Unhandled API error for %s %s", request.method, request.url.path)
    payload = ErrorResponse(
        error="internal_server_error",
        message="An unexpected server error occurred.",
        status_code=500,
    )
    return JSONResponse(status_code=500, content=jsonable_encoder(payload))
