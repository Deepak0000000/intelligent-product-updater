
import json
from pathlib import Path

import pytest

from src.monitoring import ExecutionMonitor


def test_execution_history_directory_is_created(tmp_path):

    history_dir = tmp_path / "logs" / "execution_history"

    monitor = ExecutionMonitor(history_dir)

    history_path = monitor.complete()

    assert history_dir.exists()
    assert history_path.exists()
    assert history_path.parent == history_dir


def test_execution_history_contains_required_fields(tmp_path):

    monitor = ExecutionMonitor(tmp_path)

    monitor.update_metrics(
        environment="development",
        workflow_type="DRY_RUN",
        input_validation="PASSED",
        backup_status="SUCCESS",
    )

    history_path = monitor.complete()

    with history_path.open(
        "r",
        encoding="utf-8",
    ) as file:
        record = json.load(file)

    required_fields = {
        "schema_version",
        "execution_id",
        "status",
        "started_at",
        "completed_at",
        "duration_seconds",
        "metrics",
        "error",
    }

    assert required_fields.issubset(record.keys())

    assert record["status"] == "SUCCESS"
    assert record["metrics"]["environment"] == "development"
    assert record["metrics"]["workflow_type"] == "DRY_RUN"
    assert record["metrics"]["input_validation"] == "PASSED"
    assert record["metrics"]["backup_status"] == "SUCCESS"


def test_each_execution_has_unique_id(tmp_path):

    first_monitor = ExecutionMonitor(tmp_path)
    second_monitor = ExecutionMonitor(tmp_path)

    first_path = first_monitor.complete()
    second_path = second_monitor.complete()

    assert first_monitor.execution_id != second_monitor.execution_id
    assert first_path != second_path
    assert first_path.exists()
    assert second_path.exists()


def test_failed_execution_records_exception_details(tmp_path):

    monitor = ExecutionMonitor(tmp_path)

    error = RuntimeError("Simulated workflow failure")

    history_path = monitor.fail(error)

    with history_path.open(
        "r",
        encoding="utf-8",
    ) as file:
        record = json.load(file)

    assert record["status"] == "FAILED"
    assert record["error"]["exception_type"] == "RuntimeError"
    assert record["error"]["message"] == "Simulated workflow failure"


def test_execution_history_does_not_create_temporary_files(tmp_path):

    monitor = ExecutionMonitor(tmp_path)

    monitor.complete()

    temporary_files = list(tmp_path.glob("*.tmp"))
    hidden_temporary_files = list(tmp_path.glob(".*.tmp"))

    assert temporary_files == []
    assert hidden_temporary_files == []


def test_execution_metrics_can_be_updated_multiple_times(tmp_path):

    monitor = ExecutionMonitor(tmp_path)

    monitor.update_metrics(
        input_validation="PASSED"
    )

    monitor.update_metrics(
        backup_status="SUCCESS"
    )

    monitor.update_metrics(
        integrity_status="VERIFIED"
    )

    history_path = monitor.complete()

    with history_path.open(
        "r",
        encoding="utf-8",
    ) as file:
        record = json.load(file)

    assert record["metrics"]["input_validation"] == "PASSED"
    assert record["metrics"]["backup_status"] == "SUCCESS"
    assert record["metrics"]["integrity_status"] == "VERIFIED"
