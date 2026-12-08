
import pandas as pd
import pytest

from src.updates.audit_logger import (
    AuditLogger,
    AuditLoggerError,
)


def sample_price_proposal():

    return {
        "proposal_id": "P001",
        "item_code": "ITEM001",
        "update_type": "PRICE",
        "approval_status": "APPROVED",
        "current_sale_price": 50,
        "current_mrp": 60,
        "new_sale_price": 55,
        "new_mrp": 65,
    }


def sample_stock_proposal():

    return {
        "proposal_id": "S001",
        "item_code": "ITEM002",
        "update_type": "STOCK",
        "approval_status": "APPROVED",
        "current_stock": 10,
        "delivered_quantity": 5,
        "proposed_stock": 15,
    }


def test_record_audit_event():

    logger = AuditLogger()

    record = logger.log_event(
        event_type="PROPOSAL_CREATED",
        transaction_id="TX001",
        proposal_id="P001",
        item_code="ITEM001",
        update_type="PRICE",
        approval_status="PENDING",
        execution_status="PENDING",
    )

    assert record["audit_id"] == "AUDIT-000001"
    assert record["event_type"] == "PROPOSAL_CREATED"
    assert record["transaction_id"] == "TX001"

    assert len(logger.records) == 1


def test_audit_id_increments():

    logger = AuditLogger()

    first = logger.log_event("PROPOSAL_CREATED")
    second = logger.log_event("APPROVED")

    assert first["audit_id"] == "AUDIT-000001"
    assert second["audit_id"] == "AUDIT-000002"


def test_log_price_proposal():

    logger = AuditLogger()

    record = logger.log_proposal(
        sample_price_proposal(),
        transaction_id="TX001",
        product_name="Test Product",
    )

    assert record["update_type"] == "PRICE"
    assert record["previous_value"]["sale_price"] == 50
    assert record["new_value"]["sale_price"] == 55
    assert record["product_name"] == "Test Product"


def test_log_stock_proposal():

    logger = AuditLogger()

    record = logger.log_proposal(
        sample_stock_proposal(),
        transaction_id="TX002",
    )

    assert record["update_type"] == "STOCK"
    assert record["previous_value"] == 10
    assert record["new_value"] == 15


def test_log_applied_update():

    logger = AuditLogger()

    proposal = sample_price_proposal()

    result = {
        "proposal_id": "P001",
        "item_code": "ITEM001",
        "status": "APPLIED",
    }

    record = logger.log_result(
        proposal,
        result,
        transaction_id="TX001",
    )

    assert record["event_type"] == "UPDATE_APPLIED"
    assert record["execution_status"] == "APPLIED"


def test_log_skipped_update():

    logger = AuditLogger()

    proposal = sample_price_proposal()

    result = {
        "status": "SKIPPED",
        "reason": "Approval not granted.",
    }

    record = logger.log_result(
        proposal,
        result,
    )

    assert record["event_type"] == "UPDATE_SKIPPED"
    assert record["reason"] == "Approval not granted."


def test_filter_by_item_code():

    logger = AuditLogger()

    logger.log_event(
        "PROPOSAL_CREATED",
        item_code="ITEM001",
    )

    logger.log_event(
        "UPDATE_APPLIED",
        item_code="ITEM002",
        execution_status="APPLIED",
    )

    filtered = logger.filter_records(
        item_code="ITEM001",
    )

    assert len(filtered) == 1
    assert filtered.iloc[0]["item_code"] == "ITEM001"


def test_filter_by_execution_status():

    logger = AuditLogger()

    logger.log_event(
        "UPDATE_APPLIED",
        execution_status="APPLIED",
    )

    logger.log_event(
        "UPDATE_SKIPPED",
        execution_status="SKIPPED",
    )

    filtered = logger.filter_records(
        execution_status="APPLIED",
    )

    assert len(filtered) == 1
    assert filtered.iloc[0]["execution_status"] == "APPLIED"


def test_audit_summary():

    logger = AuditLogger()

    logger.log_event("PROPOSAL_CREATED")
    logger.log_event("UPDATE_APPLIED")
    logger.log_event("UPDATE_APPLIED")
    logger.log_event("UPDATE_SKIPPED")
    logger.log_event("UPDATE_FAILED")

    summary = logger.get_summary()

    assert summary["total_events"] == 5
    assert summary["proposals_created"] == 1
    assert summary["updates_applied"] == 2
    assert summary["updates_skipped"] == 1
    assert summary["updates_failed"] == 1


def test_export_audit_to_excel(tmp_path):

    logger = AuditLogger()

    logger.log_event(
        event_type="UPDATE_APPLIED",
        transaction_id="TX001",
        item_code="ITEM001",
    )

    output_file = tmp_path / "audit.xlsx"

    result = logger.export_to_excel(
        str(output_file)
    )

    assert result["status"] == "EXPORTED"
    assert result["total_records"] == 1
    assert output_file.exists()

    exported = pd.read_excel(output_file)

    assert len(exported) == 1
    assert exported.iloc[0]["item_code"] == "ITEM001"


def test_invalid_event_type():

    logger = AuditLogger()

    with pytest.raises(AuditLoggerError):

        logger.log_event("")


def test_invalid_update_type():

    logger = AuditLogger()

    with pytest.raises(AuditLoggerError):

        logger.log_event(
            event_type="PROPOSAL_CREATED",
            update_type="INVALID",
        )


def test_invalid_proposal_is_rejected():

    logger = AuditLogger()

    with pytest.raises(AuditLoggerError):

        logger.log_proposal("invalid")


def test_invalid_result_status_is_rejected():

    logger = AuditLogger()

    proposal = sample_price_proposal()

    with pytest.raises(AuditLoggerError):

        logger.log_result(
            proposal,
            {"status": "UNKNOWN"},
        )


if __name__ == "__main__":

    pytest.main([__file__, "-v"])
