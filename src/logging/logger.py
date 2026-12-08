
"""
Centralized Application Logging

Module 15.2: Centralized Logging and Error Handling

Features:
- Console logging
- Rotating file logging
- Configurable log levels
- Timestamped log entries
- Safe logging reconfiguration
- Duplicate handler prevention
- Handler cleanup
"""

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path


_LOGGING_CONFIGURED = False

_APPLICATION_HANDLER_MARKER = "_application_logging_handler"


def setup_logging(
    log_dir: Path | str,
    log_level: str = "INFO",
    max_bytes: int = 5 * 1024 * 1024,
    backup_count: int = 5,
) -> None:
    """
    Configure or safely reconfigure application-wide logging.

    Existing application-owned handlers are closed before
    new handlers are registered.

    Unrelated third-party logging handlers are preserved.
    """

    global _LOGGING_CONFIGURED

    # Validate log level.
    normalized_level = str(log_level).upper()

    valid_levels = {
        "DEBUG",
        "INFO",
        "WARNING",
        "ERROR",
        "CRITICAL",
    }

    if normalized_level not in valid_levels:
        raise ValueError(
            f"Unsupported logging level: {log_level}"
        )

    # Validate rotation settings.
    if not isinstance(max_bytes, int) or max_bytes <= 0:
        raise ValueError(
            "max_bytes must be a positive integer."
        )

    if not isinstance(backup_count, int) or backup_count < 0:
        raise ValueError(
            "backup_count must be a non-negative integer."
        )

    numeric_level = getattr(logging, normalized_level)

    log_dir = Path(log_dir)
    log_dir.mkdir(parents=True, exist_ok=True)

    formatter = logging.Formatter(
        fmt=(
            "%(asctime)s | %(levelname)-8s | "
            "%(name)s | %(message)s"
        ),
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    root_logger = logging.getLogger()
    root_logger.setLevel(numeric_level)

    # Remove and close only handlers created by this module.
    for handler in root_logger.handlers[:]:

        if getattr(
            handler,
            _APPLICATION_HANDLER_MARKER,
            False,
        ):
            root_logger.removeHandler(handler)
            handler.close()

    # Console handler.
    console_handler = logging.StreamHandler()
    console_handler.setLevel(numeric_level)
    console_handler.setFormatter(formatter)

    setattr(
        console_handler,
        _APPLICATION_HANDLER_MARKER,
        True,
    )

    # Rotating file handler.
    file_handler = RotatingFileHandler(
        filename=log_dir / "application.log",
        maxBytes=max_bytes,
        backupCount=backup_count,
        encoding="utf-8",
    )

    file_handler.setLevel(numeric_level)
    file_handler.setFormatter(formatter)

    setattr(
        file_handler,
        _APPLICATION_HANDLER_MARKER,
        True,
    )

    root_logger.addHandler(console_handler)
    root_logger.addHandler(file_handler)

    _LOGGING_CONFIGURED = True


def get_logger(name: str) -> logging.Logger:
    """Return a named application logger."""

    return logging.getLogger(name)
