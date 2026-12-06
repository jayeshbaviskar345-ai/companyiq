"""Environment-based application settings for CompanyIQ API."""

from __future__ import annotations

import os
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import load_dotenv
from pydantic import BaseModel, ConfigDict, Field, field_validator

BACKEND_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(BACKEND_ROOT / ".env", override=False)


class Settings(BaseModel):
    """Validated runtime configuration with development-safe defaults."""

    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    app_name: str = "CompanyIQ API"
    app_version: str = "0.1.0"
    api_v1_prefix: str = "/api/v1"
    environment: str = "development"
    log_level: str = "INFO"
    max_upload_size_mb: int = 25
    max_dataset_rows: int = 100_000
    max_dataset_columns: int = 200
    max_dataset_cells: int = 1_000_000
    max_excel_uncompressed_mb: int = 200
    csv_chunk_rows: int = 10_000
    dataset_storage_dir: str = "storage/datasets"
    report_storage_dir: str = "storage/reports"
    metadata_database_path: str = "storage/metadata.sqlite3"
    gemini_api_key: str | None = None
    gemini_model: str = "gemini-3.8-flash"
    gemini_timeout_seconds: int = 30
    gemini_max_input_chars: int = 100_000
    cors_origins: list[str] = Field(
        default_factory=lambda: [
            "http://localhost:3000",
            "http://127.0.0.1:3000",
        ]
    )

    @field_validator("api_v1_prefix")
    @classmethod
    def validate_api_prefix(cls, value: str) -> str:
        if not value.startswith("/") or value == "/":
            raise ValueError("API_V1_PREFIX must be a non-root absolute path")
        return value.rstrip("/")

    @field_validator("cors_origins")
    @classmethod
    def validate_cors_origins(cls, values: list[str]) -> list[str]:
        normalized: list[str] = []
        for origin in values:
            candidate = origin.strip().rstrip("/")
            parsed = urlsplit(candidate)
            if parsed.scheme not in {"http", "https"} or not parsed.netloc:
                raise ValueError(f"Invalid CORS origin: {origin!r}")
            if parsed.path or parsed.query or parsed.fragment:
                raise ValueError("CORS origins must not include a path, query, or fragment")
            normalized.append(candidate)
        return normalized

    @field_validator("log_level")
    @classmethod
    def validate_log_level(cls, value: str) -> str:
        normalized = value.upper()
        if normalized not in {"CRITICAL", "ERROR", "WARNING", "INFO", "DEBUG"}:
            raise ValueError("LOG_LEVEL must be CRITICAL, ERROR, WARNING, INFO, or DEBUG")
        return normalized

    @field_validator("gemini_model")
    @classmethod
    def validate_gemini_model(cls, value: str) -> str:
        if not value:
            raise ValueError("GEMINI_MODEL must not be empty")
        return value

    @field_validator(
        "max_upload_size_mb",
        "max_dataset_rows",
        "max_dataset_columns",
        "max_dataset_cells",
        "max_excel_uncompressed_mb",
        "csv_chunk_rows",
        "gemini_timeout_seconds",
        "gemini_max_input_chars",
    )
    @classmethod
    def validate_positive_limits(cls, value: int) -> int:
        if value < 1:
            raise ValueError("Upload, dataset, and Gemini safety limits must be positive integers")
        return value

    @property
    def max_upload_size_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024

    @property
    def max_excel_uncompressed_bytes(self) -> int:
        return self.max_excel_uncompressed_mb * 1024 * 1024

    @classmethod
    def from_environment(cls) -> Settings:
        """Build settings from environment variables, parsing CORS origins as CSV."""

        origins_value = os.getenv("CORS_ORIGINS")
        cors_origins = (
            [origin.strip() for origin in origins_value.split(",") if origin.strip()]
            if origins_value is not None
            else ["http://localhost:3000", "http://127.0.0.1:3000"]
        )
        return cls(
            app_name=os.getenv("APP_NAME", "CompanyIQ API"),
            app_version=os.getenv("APP_VERSION", "0.1.0"),
            api_v1_prefix=os.getenv("API_V1_PREFIX", "/api/v1"),
            environment=os.getenv("APP_ENV", "development"),
            log_level=os.getenv("LOG_LEVEL", "INFO"),
            max_upload_size_mb=int(os.getenv("MAX_UPLOAD_SIZE_MB", "25")),
            max_dataset_rows=int(os.getenv("MAX_DATASET_ROWS", "100000")),
            max_dataset_columns=int(os.getenv("MAX_DATASET_COLUMNS", "200")),
            max_dataset_cells=int(os.getenv("MAX_DATASET_CELLS", "1000000")),
            max_excel_uncompressed_mb=int(os.getenv("MAX_EXCEL_UNCOMPRESSED_MB", "200")),
            csv_chunk_rows=int(os.getenv("CSV_CHUNK_ROWS", "10000")),
            dataset_storage_dir=os.getenv("DATASET_STORAGE_DIR", "storage/datasets"),
            report_storage_dir=os.getenv("REPORT_STORAGE_DIR", "storage/reports"),
            metadata_database_path=os.getenv(
                "METADATA_DATABASE_PATH", "storage/metadata.sqlite3"
            ),
            gemini_api_key=os.getenv("GEMINI_API_KEY") or None,
            gemini_model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
            gemini_timeout_seconds=int(os.getenv("GEMINI_TIMEOUT_SECONDS", "30")),
            gemini_max_input_chars=int(os.getenv("GEMINI_MAX_INPUT_CHARS", "100000")),
            cors_origins=cors_origins,
        )


settings = Settings.from_environment()
