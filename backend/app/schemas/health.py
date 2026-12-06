"""Response schema for the API health endpoint."""

from pydantic import BaseModel, ConfigDict


class HealthResponse(BaseModel):
    """Public application status and version metadata."""

    model_config = ConfigDict(extra="forbid")

    application_name: str
    status: str
    version: str
