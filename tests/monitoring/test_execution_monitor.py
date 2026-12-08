
import json

import pytest

from src.monitoring import (
    ExecutionMonitor,
    ExecutionMonitorError,
)


def test_execution_monitor_records_success(tmp_path):

    monitor = ExecutionMonitor(
        history_dir=tmp_path
    )

    monitor.update_metrics({
        "total_products": 9,
        "matched_products": 1,
    })

    history_path = monitor.complete()

    assert history_path.exists()

    with history_path.open(
        "r",
        encoding="utf-8",
    ) as file:
        record = json.load(file)

    assert record["status"] == "SUCCESS"
    assert record["execution_id"] == monitor.execution_id
    assert record["metrics"]["total_products"] == 9
    assert record["metrics"]["matched_products"] == 1
    assert record["error"] is None
    assert record["duration_seconds"] >= 0
    assert record["completed_at"] is not None


def test_execution_monitor_records_failure(tmp_path):

    monitor = ExecutionMonitor(
        history_dir=tmp_path
    )

    error = ValueError("Test execution failure")

    history_path = monitor.fail(error)

    with history_path.open(
        "r",
        encoding="utf-8",
    ) as file:
        record = json.load(file)

    assert record["status"] == "FAILED"

    assert record["error"]["exception_type"] == "ValueError"

    assert record["error"]["message"] == "Test execution failure"


def test_execution_monitor_preserves_metrics_on_failure(tmp_path):

    monitor = ExecutionMonitor(
        history_dir=tmp_path
    )

    monitor.update_metrics(
        workflow_type="DRY_RUN",
        verified_backups=2,
    )

    history_path = monitor.fail(
        RuntimeError("Workflow interrupted")
    )

    with history_path.open(
        "r",
        encoding="utf-8",
    ) as file:
        record = json.load(file)

    assert record["metrics"]["workflow_type"] == "DRY_RUN"
    assert record["metrics"]["verified_backups"] == 2
    assert record["status"] == "FAILED"


def test_execution_monitor_rejects_updates_after_completion(tmp_path):

    monitor = ExecutionMonitor(
        history_dir=tmp_path
    )

    monitor.complete()

    with pytest.raises(ExecutionMonitorError):
        monitor.update_metrics(
            total_products=10
        )


def test_execution_monitor_rejects_double_completion(tmp_path):

    monitor = ExecutionMonitor(
        history_dir=tmp_path
    )

    monitor.complete()

    with pytest.raises(ExecutionMonitorError):
        monitor.complete()


def test_execution_monitor_rejects_invalid_metrics(tmp_path):

    monitor = ExecutionMonitor(
        history_dir=tmp_path
    )

    with pytest.raises(TypeError):
        monitor.update_metrics("invalid")
