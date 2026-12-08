
"""
Execution Monitoring

Module 15.7: Application Monitoring and Execution History

Features:
- Unique execution IDs.
- UTC start and completion timestamps.
- Execution duration measurement.
- SUCCESS and FAILED status tracking.
- Structured JSON execution history.
- Atomic history-file creation.
- Exception information recording.
"""

import json
import os
import tempfile
import time
import uuid

from datetime import datetime, timezone
from pathlib import Path


class ExecutionMonitorError(Exception):
    """Raised when execution monitoring fails."""


class ExecutionMonitor:
    """Tracks and persists an individual application execution."""

    def __init__(self, history_dir):
        self.history_dir = Path(history_dir)

        self.execution_id = uuid.uuid4().hex

        self.started_at = datetime.now(
            timezone.utc
        )

        self._start_time = time.perf_counter()

        self.status = "RUNNING"
        self.completed_at = None
        self.duration_seconds = None

        self.metrics = {}
        self.error = None

        self._finalized = False

    def update_metrics(self, metrics=None, **kwargs):
        """Update execution metrics while the run is active."""

        if self._finalized:
            raise ExecutionMonitorError(
                "Cannot update metrics after execution is finalized."
            )

        if metrics is not None:
            if not isinstance(metrics, dict):
                raise TypeError("metrics must be a dictionary.")

            self.metrics.update(metrics)

        self.metrics.update(kwargs)

    def _build_record(self):
        """Build the structured execution history record."""

        return {
            "schema_version": 1,
            "execution_id": self.execution_id,
            "status": self.status,
            "started_at": self.started_at.isoformat(),
            "completed_at": (
                self.completed_at.isoformat()
                if self.completed_at
                else None
            ),
            "duration_seconds": self.duration_seconds,
            "metrics": self.metrics,
            "error": self.error,
        }

    def _persist_record(self):
        """Atomically persist execution history as a JSON file."""

        temporary_path = None

        try:
            self.history_dir.mkdir(
                parents=True,
                exist_ok=True,
            )

            destination = (
                self.history_dir
                / f"{self.execution_id}.json"
            )

            file_descriptor, temporary_name = tempfile.mkstemp(
                prefix=f".{self.execution_id}_",
                suffix=".tmp",
                dir=str(self.history_dir),
            )

            temporary_path = Path(temporary_name)

            with os.fdopen(
                file_descriptor,
                "w",
                encoding="utf-8",
            ) as file:

                json.dump(
                    self._build_record(),
                    file,
                    indent=4,
                    ensure_ascii=False,
                    default=str,
                )

                file.flush()
                os.fsync(file.fileno())

            os.replace(
                temporary_path,
                destination,
            )

            temporary_path = None

            return destination

        except (OSError, TypeError, ValueError) as exc:

            raise ExecutionMonitorError(
                f"Failed to persist execution history: {exc}"
            ) from exc

        finally:

            if temporary_path is not None:
                try:
                    temporary_path.unlink(missing_ok=True)
                except OSError:
                    pass

    def _finalize(self, status):
        """Finalize execution timing and status."""

        if self._finalized:
            raise ExecutionMonitorError(
                "Execution has already been finalized."
            )

        self.completed_at = datetime.now(
            timezone.utc
        )

        self.duration_seconds = round(
            time.perf_counter() - self._start_time,
            6,
        )

        self.status = status
        self._finalized = True

        return self._persist_record()

    def complete(self, metrics=None):
        """Record a successful execution."""

        if metrics is not None:
            self.update_metrics(metrics)

        return self._finalize("SUCCESS")

    def fail(self, exception, metrics=None):
        """Record a failed execution and its exception details."""

        if not isinstance(exception, BaseException):
            raise TypeError(
                "exception must be an exception instance."
            )

        if metrics is not None:
            self.update_metrics(metrics)

        self.error = {
            "exception_type": type(exception).__name__,
            "message": str(exception),
        }

        return self._finalize("FAILED")
