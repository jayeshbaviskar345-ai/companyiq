"""Public and internal Pydantic models for uploaded datasets."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

FileFormat = Literal["csv", "xlsx", "xls"]


class DatasetMetadata(BaseModel):
    """Metadata returned to API clients; never includes a storage path."""

    model_config = ConfigDict(extra="forbid")

    dataset_id: str
    original_filename: str
    file_format: FileFormat
    file_size: int = Field(ge=0)
    total_rows: int = Field(ge=0)
    total_columns: int = Field(ge=0)
    column_names: list[str]
    data_types: dict[str, str]
    uploaded_at: datetime


class StoredDataset(DatasetMetadata):
    """Internal metadata record containing only the generated storage filename."""

    storage_filename: str


class DatasetListResponse(BaseModel):
    """Collection response for dataset metadata."""

    items: list[DatasetMetadata]
    total: int = Field(ge=0)


class DatasetPreviewResponse(BaseModel):
    """Paginated row preview and metadata for a dataset."""

    metadata: DatasetMetadata
    column_names: list[str]
    data_types: dict[str, str]
    rows: list[dict[str, Any]]
    limit: int = Field(ge=1)
    offset: int = Field(ge=0)
    returned_rows: int = Field(ge=0)
