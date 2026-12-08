
import pandas as pd
import pytest

from src.updates.catalogue_updater import (
    CatalogueUpdater,
    CatalogueUpdateError,
)


def sample_catalogue():

    return pd.DataFrame([
        {
            "item_code": "ITEM001",
            "sale_price": 50,
            "mrp": 60,
            "stock": 10,
            "quantity": 500,
            "unit": "ml",
            "brand": "Test Brand",
        },
        {
            "item_code": "ITEM002",
            "sale_price": 100,
            "mrp": 120,
            "stock": 20,
            "quantity": 1,
            "unit": "kg",
            "brand": "Test Brand",
        },
    ])


def test_approved_price_update():

    updater = CatalogueUpdater()
    catalogue = sample_catalogue()

    proposals = [{
        "proposal_id": "P001",
        "item_code": "ITEM001",
        "update_type": "PRICE",
        "approval_status": "APPROVED",
        "new_sale_price": 55,
        "new_mrp": 65,
    }]

    updated, results = updater.apply_approved_proposals(
        catalogue,
        proposals,
    )

    assert updated.loc[0, "sale_price"] == 55
    assert updated.loc[0, "mrp"] == 65
    assert results[0]["status"] == "APPLIED"

    # Original catalogue must remain unchanged.
    assert catalogue.loc[0, "sale_price"] == 50
    assert catalogue.loc[0, "mrp"] == 60


def test_approved_stock_update():

    updater = CatalogueUpdater()
    catalogue = sample_catalogue()

    proposals = [{
        "proposal_id": "S001",
        "item_code": "ITEM001",
        "update_type": "STOCK",
        "approval_status": "APPROVED",
        "current_stock": 10,
        "delivered_quantity": 5,
        "proposed_stock": 15,
        "stock_unit": "bundle",
        "delivered_unit": "bundle",
    }]

    updated, results = updater.apply_approved_proposals(
        catalogue,
        proposals,
    )

    assert updated.loc[0, "stock"] == 15
    assert catalogue.loc[0, "stock"] == 10
    assert results[0]["status"] == "APPLIED"


def test_pending_proposal_is_skipped():

    updater = CatalogueUpdater()
    catalogue = sample_catalogue()

    proposals = [{
        "proposal_id": "P002",
        "item_code": "ITEM001",
        "update_type": "PRICE",
        "approval_status": "PENDING",
        "new_sale_price": 55,
        "new_mrp": 65,
    }]

    updated, results = updater.apply_approved_proposals(
        catalogue,
        proposals,
    )

    assert updated.loc[0, "sale_price"] == 50
    assert results[0]["status"] == "SKIPPED"


def test_duplicate_item_code_is_blocked():

    updater = CatalogueUpdater()

    catalogue = sample_catalogue()

    duplicate = pd.concat(
        [catalogue, catalogue.iloc[[0]]],
        ignore_index=True,
    )

    proposals = [{
        "proposal_id": "P003",
        "item_code": "ITEM001",
        "update_type": "PRICE",
        "approval_status": "APPROVED",
        "new_sale_price": 55,
        "new_mrp": 65,
    }]

    with pytest.raises(CatalogueUpdateError):
        updater.apply_approved_proposals(
            duplicate,
            proposals,
        )


def test_sale_price_above_mrp_is_blocked():

    updater = CatalogueUpdater()
    catalogue = sample_catalogue()

    proposals = [{
        "proposal_id": "P004",
        "item_code": "ITEM001",
        "update_type": "PRICE",
        "approval_status": "APPROVED",
        "new_sale_price": 70,
        "new_mrp": 60,
    }]

    with pytest.raises(CatalogueUpdateError):
        updater.apply_approved_proposals(
            catalogue,
            proposals,
        )


def test_non_bundle_stock_update_is_blocked():

    updater = CatalogueUpdater()
    catalogue = sample_catalogue()

    proposals = [{
        "proposal_id": "S002",
        "item_code": "ITEM001",
        "update_type": "STOCK",
        "approval_status": "APPROVED",
        "current_stock": 10,
        "delivered_quantity": 5,
        "proposed_stock": 15,
        "stock_unit": "bundle",
        "delivered_unit": "piece",
    }]

    with pytest.raises(CatalogueUpdateError):
        updater.apply_approved_proposals(
            catalogue,
            proposals,
        )


def test_stale_stock_proposal_is_blocked():

    updater = CatalogueUpdater()
    catalogue = sample_catalogue()

    proposals = [{
        "proposal_id": "S003",
        "item_code": "ITEM001",
        "update_type": "STOCK",
        "approval_status": "APPROVED",
        "current_stock": 8,
        "delivered_quantity": 5,
        "proposed_stock": 13,
        "stock_unit": "bundle",
        "delivered_unit": "bundle",
    }]

    with pytest.raises(CatalogueUpdateError):
        updater.apply_approved_proposals(
            catalogue,
            proposals,
        )


def test_proposal_cannot_be_applied_twice():

    updater = CatalogueUpdater()
    catalogue = sample_catalogue()

    proposals = [{
        "proposal_id": "P005",
        "item_code": "ITEM001",
        "update_type": "PRICE",
        "approval_status": "APPROVED",
        "new_sale_price": 55,
        "new_mrp": 65,
    }]

    updater.apply_approved_proposals(
        catalogue,
        proposals,
    )

    with pytest.raises(CatalogueUpdateError):
        updater.apply_approved_proposals(
            catalogue,
            proposals,
        )


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
