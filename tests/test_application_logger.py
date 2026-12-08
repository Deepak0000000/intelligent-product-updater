"""
Centralized Logging Tests

Module 15.2.1: Automated Logging Tests
"""

import logging

import pytest

import src.logging.logger as logger_module
from src.logging import get_logger, setup_logging


@pytest.fixture
def isolated_logging(monkeypatch):
    """
    Isolate logging configuration for each test.
    Preserve and restore existing root handlers.
    """

    root_logger = logging.getLogger()
    original_handlers = root_logger.handlers[:]

    for handler in original_handlers:
        root_logger.removeHandler(handler)

    monkeypatch.setattr(
        logger_module,
        "_LOGGING_CONFIGURED",
        False,
    )

    yield

    # Remove and close handlers created by the test.
    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)
        handler.close()

    # Restore original handlers.
    for handler in original_handlers:
        root_logger.addHandler(handler)


def test_console_and_file_logging(tmp_path, isolated_logging, capsys):
    """Verify that logs appear in the console and log file."""

    setup_logging(
        log_dir=tmp_path,
        log_level="INFO",
    )

    logger = get_logger("test.console")
    logger.info("Test logging message")

    captured = capsys.readouterr()

    log_file = tmp_path / "application.log"

    assert "Test logging message" in captured.err
    assert log_file.exists()

    content = log_file.read_text(encoding="utf-8")

    assert "Test logging message" in content
    assert "INFO" in content


def test_log_level_filtering(tmp_path, isolated_logging):
    """Verify that messages below the configured level are ignored."""

    setup_logging(
        log_dir=tmp_path,
        log_level="WARNING",
    )

    logger = get_logger("test.level")

    logger.debug("Debug message")
    logger.info("Info message")
    logger.warning("Warning message")
    logger.error("Error message")

    content = (
        tmp_path / "application.log"
    ).read_text(encoding="utf-8")

    assert "Debug message" not in content
    assert "Info message" not in content
    assert "Warning message" in content
    assert "Error message" in content


def test_rotating_file_handler_configuration(
    tmp_path,
    isolated_logging,
):
    """Verify that rotating file logging is configured."""

    setup_logging(
        log_dir=tmp_path,
        log_level="INFO",
        max_bytes=1024,
        backup_count=3,
    )

    root_logger = logging.getLogger()

    rotating_handlers = [
        handler
        for handler in root_logger.handlers
        if isinstance(
            handler,
            logging.handlers.RotatingFileHandler,
        )
    ]

    assert len(rotating_handlers) == 1

    handler = rotating_handlers[0]

    assert handler.maxBytes == 1024
    assert handler.backupCount == 3


def test_repeated_setup_does_not_duplicate_handlers(
    tmp_path,
    isolated_logging,
):
    """Verify that repeated setup does not add duplicate handlers."""

    setup_logging(
        log_dir=tmp_path,
        log_level="INFO",
    )

    root_logger = logging.getLogger()

    initial_handler_count = len(root_logger.handlers)

    setup_logging(
        log_dir=tmp_path,
        log_level="INFO",
    )

    assert len(root_logger.handlers) == initial_handler_count


def test_exception_traceback_is_logged(
    tmp_path,
    isolated_logging,
):
    """Verify that exception tracebacks are written to the log file."""

    setup_logging(
        log_dir=tmp_path,
        log_level="ERROR",
    )

    logger = get_logger("test.exception")

    try:
        raise ValueError("Test exception")
    except ValueError:
        logger.exception("An exception occurred")

    content = (
        tmp_path / "application.log"
    ).read_text(encoding="utf-8")

    assert "An exception occurred" in content
    assert "ValueError: Test exception" in content
    assert "Traceback" in content


def test_logging_can_be_reconfigured(
    tmp_path,
    isolated_logging,
):
    """Verify that logging can change directory and log level."""

    first_dir = tmp_path / "first"
    second_dir = tmp_path / "second"

    setup_logging(
        log_dir=first_dir,
        log_level="WARNING",
    )

    logger = get_logger("test.reconfiguration")
    logger.warning("First directory message")

    setup_logging(
        log_dir=second_dir,
        log_level="DEBUG",
    )

    logger.debug("Second directory debug message")

    first_content = (
        first_dir / "application.log"
    ).read_text(encoding="utf-8")

    second_content = (
        second_dir / "application.log"
    ).read_text(encoding="utf-8")

    assert "First directory message" in first_content
    assert "Second directory debug message" not in first_content

    assert "Second directory debug message" in second_content

    root_logger = logging.getLogger()

    application_handlers = [
        handler
        for handler in root_logger.handlers
        if getattr(
            handler,
            logger_module._APPLICATION_HANDLER_MARKER,
            False,
        )
    ]

    assert len(application_handlers) == 2


@pytest.mark.parametrize(
    "configuration",
    [
        {"max_bytes": 0},
        {"max_bytes": -100},
        {"backup_count": -1},
    ],
)
def test_invalid_rotation_configuration(
    tmp_path,
    isolated_logging,
    configuration,
):
    """Verify invalid rotation settings are rejected."""

    with pytest.raises(ValueError):
        setup_logging(
            log_dir=tmp_path,
            **configuration,
        )
