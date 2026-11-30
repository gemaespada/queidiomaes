"""Privacy-preserving logging configuration.

Security & Privacy Policy:
User-submitted texts and translated outputs MUST NEVER be written to application logs.
Only structural metadata (e.g., character count, language codes, status codes) may be logged.
"""

from __future__ import annotations

import logging
import sys


def configure_logging(log_level: str = "INFO") -> logging.Logger:
    """Configure and return the root application logger with safe formatting."""
    logger = logging.getLogger("queidiomaes")
    level = getattr(logging, log_level.upper(), logging.INFO)
    logger.setLevel(level)

    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setLevel(level)
        formatter = logging.Formatter(
            fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
            datefmt="%Y-%m-%dT%H:%M:%S%z",
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)

    logger.propagate = False
    return logger


def get_logger(name: str | None = None) -> logging.Logger:
    """Return a scoped logger under the 'queidiomaes' namespace."""
    base = "queidiomaes"
    full_name = f"{base}.{name}" if name else base
    return logging.getLogger(full_name)
