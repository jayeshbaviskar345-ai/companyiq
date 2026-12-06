"""Expected service-level errors that may be safely exposed to API clients."""


class DatasetServiceError(Exception):
    """Expected dataset operation failure with a safe HTTP status and message."""

    def __init__(self, status_code: int, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.message = message
