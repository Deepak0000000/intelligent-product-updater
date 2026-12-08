
import pandas as pd
import pytest
from openpyxl import load_workbook

from src.reporting.audit_report import (
    AuditReport,
    AuditReportError,
)


class MockAuditLogger:

    def __init__(self, records):
        self.records = records

    def get_records(self):
        return self.records


@pytest.fixture
def audit_records():
    return [
        {
            "audit_id": "AUDIT-001",
            "timestamp": "2026-12-07 09:00:00",
            "event_type": "UPDATE_APPLIED",
            "transaction_id": "TXN-001",
            "proposal_id": "PRICE-1-87",
            "item_code": "22004",
            "product_name": "Spinach",
            "update_type": "PRICE",
            "previous_value": {
                "sale_price": 40,
                "mrp": 50,
            },
            "new_value": {
                "sale_price": 45,
                "mrp": 55,
            },
            "approval_status": "APPROVED",
            "execution_status": "APPLIED",
            "reason": "Approved price update.",
        },
        {
            "audit_id": "AUDIT-002",
            "timestamp": "2026-12-07 09:01:00",
            "event_type": "UPDATE_SKIPPED",
            "transaction_id": "TXN-001",
            "proposal_id": "STOCK-1-87",
            "item_code": "22004",
            "product_name": "Spinach",
            "update_type": "STOCK",
            "previous_value": 990,
            "new_value": 1035,
            "approval_status": "PENDING",
            "execution_status": "SKIPPED",
            "reason": "Manual approval not granted.",
        },
        {
            "audit_id": "AUDIT-003",
            "timestamp": "2026-12-07 09:02:00",
            "event_type": "TRANSACTION_ROLLED_BACK",
            "transaction_id": "TXN-002",
            "proposal_id": None,
            "item_code": None,
            "product_name": None,
            "update_type": None,
            "previous_value": None,
            "new_value": None,
            "approval_status": None,
            "execution_status": "FAILED",
            "reason": "Transaction rollback test.",
        },
    ]


@pytest.fixture
def audit_logger(audit_records):
    return MockAuditLogger(audit_records)


@pytest.fixture
def audit_report():
    return AuditReport()


def test_generate_report(audit_report, audit_logger):
    report = audit_report.generate_report(audit_logger)

    assert len(report) == 3
    assert "proposal_id" in report.columns
    assert "execution_status" in report.columns


def test_generate_empty_report(audit_report):
    logger = MockAuditLogger([])

    report = audit_report.generate_report(logger)

    assert report.empty
    assert list(report.columns) == audit_report.REPORT_COLUMNS


def test_filter_by_proposal_id(audit_report, audit_logger):
    report = audit_report.generate_report(audit_logger)

    filtered = audit_report.filter_report(
        report,
        proposal_id="PRICE-1-87",
    )

    assert len(filtered) == 1
    assert filtered.iloc[0]["proposal_id"] == "PRICE-1-87"


def test_filter_by_execution_status(audit_report, audit_logger):
    report = audit_report.generate_report(audit_logger)

    filtered = audit_report.filter_report(
        report,
        execution_status="SKIPPED",
    )

    assert len(filtered) == 1
    assert filtered.iloc[0]["execution_status"] == "SKIPPED"


def test_filter_by_item_code(audit_report, audit_logger):
    report = audit_report.generate_report(audit_logger)

    filtered = audit_report.filter_report(
        report,
        item_code="22004",
    )

    assert len(filtered) == 2


def test_get_summary(audit_report, audit_logger):
    report = audit_report.generate_report(audit_logger)

    summary = audit_report.get_summary(report)

    assert summary["total_events"] == 3
    assert summary["total_transactions"] == 2
    assert summary["total_proposals"] == 2
    assert summary["updates_applied"] == 1
    assert summary["updates_skipped"] == 1
    assert summary["updates_failed"] == 1
    assert summary["approved_events"] == 1
    assert summary["rolled_back_transactions"] == 1


def test_export_report(audit_report, audit_logger, tmp_path):
    report = audit_report.generate_report(audit_logger)

    output_path = tmp_path / "audit_report.xlsx"

    result = audit_report.export_report(
        report,
        output_path,
    )

    assert result["status"] == "SUCCESS"
    assert output_path.exists()
    assert result["total_events"] == 3

    workbook = load_workbook(output_path)

    assert "Audit Records" in workbook.sheetnames
    assert "Audit Summary" in workbook.sheetnames

    assert workbook["Audit Records"].max_row == 4
    assert workbook["Audit Summary"].max_row > 1

    workbook.close()


def test_original_audit_records_unchanged(
    audit_report,
    audit_logger,
):
    original = [record.copy() for record in audit_logger.records]

    audit_report.generate_report(audit_logger)

    assert audit_logger.records == original


def test_invalid_logger_rejected(audit_report):
    with pytest.raises(AuditReportError):
        audit_report.generate_report(object())


def test_invalid_export_extension_rejected(
    audit_report,
    audit_logger,
    tmp_path,
):
    report = audit_report.generate_report(audit_logger)

    output_path = tmp_path / "audit_report.csv"

    with pytest.raises(AuditReportError):
        audit_report.export_report(
            report,
            output_path,
        )
