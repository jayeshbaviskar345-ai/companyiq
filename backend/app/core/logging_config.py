"""Basic logging configuration shared by the API application."""

import logging

from app.core.config import settings


def configure_logging() -> None:
    """Configure standard-library logging from the validated log level."""

    logging.basicConfig(
        level=getattr(logging, settings.log_level),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
