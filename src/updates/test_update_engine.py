
import pandas as pd
import pytest

from src.updates.update_engine import (
    UpdateEngine,
    UpdateEngineError,
)


def sample_catalogue():

    return pd.DataFrame([
        {
            "item_code": "ITEM001",
            "sale_price": 50.0,
            "mrp": 60.0,
            "stock_quantity": 10.0,
        },
        {
            "item_code": "ITEM002",
            "sale_price": 100.0,
            "mrp": 120.0,
            "stock_quantity": 20.0,
        },
    ])


def sample_proposals():

    return pd.DataFrame([
        {
            "proposal_id": "P001",
            "proposal_type": "PRICE",
            "item_code": "ITEM001",
            "product_name": "Product One",
            "old_value": {
                "sale_price": 50.0,
                "mrp": 60.0,
            },
            "new_value": {
                "sale_price": 55.0,
                "mrp": 65.0,
            },
            "sale_price": 55.0,
            "mrp": 65.0,
            "current_stock": None,
            "delivered_quantity": None,
            "proposed_stock": None,
            "stock_unit": None,
            "delivered_unit": None,
            "validation_status": "READY_FOR_REVIEW",
        },
        {
            "proposal_id": "S001",
            "proposal_type": "STOCK",
            "item_code": "ITEM002",
            "product_name": "Product Two",
            "old_value": 20.0,
            "new_value": 25.0,
            "sale_price": None,
            "mrp": None,
            "current_stock": 20.0,
            "delivered_quantity": 5.0,
            "proposed_stock": 25.0,
            "stock_unit": "bundle",
            "delivered_unit": "bundle",
            "validation_status": "READY_FOR_REVIEW",
        },
    ])


def test_approved_price_update():

    engine = UpdateEngine()

    catalogue = sample_catalogue()

    result = engine.execute(
        catalogue,
        sample_proposals(),
        approved_proposal_ids=["P001"],
    )

    updated = result["updated_catalogue"]

    assert updated.loc[0, "sale_price"] == 55.0
    assert updated.loc[0, "mrp"] == 65.0

    assert result["transaction_result"]["status"] == "COMMITTED"


def test_approved_stock_update():

    engine = UpdateEngine()

    result = engine.execute(
        sample_catalogue(),
        sample_proposals(),
        approved_proposal_ids=["S001"],
    )

    updated = result["updated_catalogue"]

    assert updated.loc[1, "stock_quantity"] == 25.0

    # Temporary stock column must not leak into output.
    assert "stock" not in updated.columns


def test_pending_proposals_are_not_applied():

    engine = UpdateEngine()

    result = engine.execute(
        sample_catalogue(),
        sample_proposals(),
        approved_proposal_ids=[],
    )

    updated = result["updated_catalogue"]

    assert updated.loc[0, "sale_price"] == 50.0
    assert updated.loc[1, "stock_quantity"] == 20.0

    assert all(
        item["status"] == "SKIPPED"
        for item in result["execution_results"]
    )


def test_both_updates_are_applied():

    engine = UpdateEngine()

    result = engine.execute(
        sample_catalogue(),
        sample_proposals(),
        approved_proposal_ids=["P001", "S001"],
    )

    updated = result["updated_catalogue"]

    assert updated.loc[0, "sale_price"] == 55.0
    assert updated.loc[1, "stock_quantity"] == 25.0

    assert result["audit_summary"]["updates_applied"] == 2


def test_original_catalogue_remains_unchanged():

    engine = UpdateEngine()

    catalogue = sample_catalogue()
    original = catalogue.copy(deep=True)

    result = engine.execute(
        catalogue,
        sample_proposals(),
        approved_proposal_ids=["P001", "S001"],
    )

    pd.testing.assert_frame_equal(catalogue, original)

    assert result["original_catalogue_unchanged"] is True


def test_audit_records_are_created():

    engine = UpdateEngine()

    result = engine.execute(
        sample_catalogue(),
        sample_proposals(),
        approved_proposal_ids=["P001"],
    )

    records = engine.audit_logger.get_records()

    # Two proposal events and two execution result events.
    assert len(records) == 4

    assert result["audit_summary"]["proposals_created"] == 2
    assert result["audit_summary"]["updates_applied"] == 1
    assert result["audit_summary"]["updates_skipped"] == 1


def test_duplicate_proposal_ids_are_rejected():

    engine = UpdateEngine()

    proposals = sample_proposals()

    proposals.loc[1, "proposal_id"] = "P001"

    with pytest.raises(UpdateEngineError):

        engine.execute(
            sample_catalogue(),
            proposals,
            approved_proposal_ids=["P001"],
        )


def test_blocked_proposal_is_not_applied():

    engine = UpdateEngine()

    proposals = sample_proposals()

    proposals.loc[0, "validation_status"] = "BLOCKED"

    result = engine.execute(
        sample_catalogue(),
        proposals,
        approved_proposal_ids=["P001"],
    )

    assert result["updated_catalogue"].loc[
        0, "sale_price"
    ] == 50.0


def test_unknown_approval_id_is_rejected():

    engine = UpdateEngine()

    with pytest.raises(UpdateEngineError):

        engine.execute(
            sample_catalogue(),
            sample_proposals(),
            approved_proposal_ids=["UNKNOWN"],
        )


def test_empty_catalogue_is_rejected():

    engine = UpdateEngine()

    with pytest.raises(UpdateEngineError):

        engine.execute(
            pd.DataFrame(),
            sample_proposals(),
        )


def test_empty_proposals_are_rejected():

    engine = UpdateEngine()

    with pytest.raises(UpdateEngineError):

        engine.execute(
            sample_catalogue(),
            pd.DataFrame(),
        )


def test_missing_proposal_columns_are_rejected():

    engine = UpdateEngine()

    with pytest.raises(UpdateEngineError):

        engine.execute(
            sample_catalogue(),
            pd.DataFrame({
                "proposal_id": ["P001"],
            }),
        )


def test_original_stock_column_is_preserved():

    engine = UpdateEngine()

    catalogue = pd.DataFrame([
        {
            "item_code": "ITEM001",
            "sale_price": 50.0,
            "mrp": 60.0,
            "stock": 10.0,
        }
    ])

    proposal = pd.DataFrame([
        {
            "proposal_id": "S001",
            "proposal_type": "STOCK",
            "item_code": "ITEM001",
            "product_name": "Product One",
            "old_value": 10.0,
            "new_value": 15.0,
            "sale_price": None,
            "mrp": None,
            "current_stock": 10.0,
            "delivered_quantity": 5.0,
            "proposed_stock": 15.0,
            "stock_unit": "bundle",
            "delivered_unit": "bundle",
            "validation_status": "READY_FOR_REVIEW",
        }
    ])

    result = engine.execute(
        catalogue,
        proposal,
        approved_proposal_ids=["S001"],
    )

    updated = result["updated_catalogue"]

    assert updated.loc[0, "stock"] == 15.0
    assert "stock_quantity" not in updated.columns


def test_conflicting_stock_columns_are_rejected():

    engine = UpdateEngine()

    catalogue = sample_catalogue()
    catalogue["stock"] = [999.0, 999.0]

    with pytest.raises(UpdateEngineError):

        engine.execute(
            catalogue,
            sample_proposals(),
        )


if __name__ == "__main__":

    pytest.main([__file__, "-v"])
