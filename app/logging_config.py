"""Application logging configuration."""

import logging


def configure_logging() -> None:
    """Configure concise production-friendly application logs."""

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
