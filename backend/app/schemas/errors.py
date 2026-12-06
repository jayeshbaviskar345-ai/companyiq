"""Public error response schema."""

from pydantic import BaseModel, ConfigDict


class ErrorResponse(BaseModel):
    """Sanitized API error payload that does not expose internal exception data."""

    model_config = ConfigDict(extra="forbid")

    error: str
    message: str
    status_code: int
