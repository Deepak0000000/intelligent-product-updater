
"""
Update Proposal Engine Tests
"""

import pandas as pd
import pytest

from src.updates.update_proposal import (
    UpdateProposal,
    UpdateProposalError,
)


def create_test_data():

    farmer_df = pd.DataFrame(
        [
            {
                "canonical_farmer_name": "spinach",
                "sale_price": 110,
                "mrp": 130,
                "delivered_quantity": 45,
                "unit": "bundle",
            }
        ]
    )

    catalogue_df = pd.DataFrame(
        [
            {
                "item_code": "ITEM001",
                "sale_price": 100,
                "mrp": 120,
                "stock_quantity": 990,
            }
        ]
    )

    matching_results = pd.DataFrame(
        [
            {
                "farmer_index": 0,
                "match_status": "EXACT_MATCH",
                "matched_catalogue_index": 0,
                "matched_item_code": "ITEM001",
                "farmer_product_name": "spinach",
            }
        ]
    )

    return farmer_df, catalogue_df, matching_results


def test_valid_price_and_stock_proposals():

    farmer, catalogue, matches = create_test_data()

    original_catalogue = catalogue.copy(deep=True)

    engine = UpdateProposal()

    proposals = engine.generate_proposals(
        farmer,
        catalogue,
        matches,
        stock_semantics_confirmed=True,
    )

    assert len(proposals) == 2

    price = proposals[
        proposals["proposal_type"] == "PRICE"
    ].iloc[0]

    stock = proposals[
        proposals["proposal_type"] == "STOCK"
    ].iloc[0]

    assert price["validation_status"] == "READY_FOR_REVIEW"
    assert price["approval_status"] == "PENDING"

    assert stock["current_stock"] == 990
    assert stock["delivered_quantity"] == 45
    assert stock["proposed_stock"] == 1035
    assert stock["stock_unit"] == "bundle"

    assert stock["validation_status"] == "READY_FOR_REVIEW"
    assert stock["approval_status"] == "PENDING"

    pd.testing.assert_frame_equal(
        catalogue,
        original_catalogue,
    )

    print("Valid price and stock proposal test passed!")


def test_duplicate_item_code_is_blocked():

    farmer, catalogue, matches = create_test_data()

    duplicate_row = catalogue.iloc[0].copy()

    catalogue = pd.concat(
        [
            catalogue,
            pd.DataFrame([duplicate_row]),
        ],
        ignore_index=True,
    )

    engine = UpdateProposal()

    proposals = engine.generate_proposals(
        farmer,
        catalogue,
        matches,
        stock_semantics_confirmed=True,
    )

    assert len(proposals) == 2

    assert all(
        proposals["validation_status"] == "BLOCKED"
    )

    assert all(
        proposals["approval_status"] == "BLOCKED"
    )

    print("Duplicate item code blocking test passed!")


def test_existing_invalid_catalogue_price_is_blocked():

    farmer, catalogue, matches = create_test_data()

    catalogue.loc[0, "sale_price"] = 150
    catalogue.loc[0, "mrp"] = 120

    engine = UpdateProposal()

    proposals = engine.generate_proposals(
        farmer,
        catalogue,
        matches,
        stock_semantics_confirmed=True,
    )

    price = proposals[
        proposals["proposal_type"] == "PRICE"
    ].iloc[0]

    stock = proposals[
        proposals["proposal_type"] == "STOCK"
    ].iloc[0]

    assert price["validation_status"] == "BLOCKED"

    # Existing price errors do not automatically block
    # an otherwise valid stock proposal.
    assert stock["validation_status"] == "READY_FOR_REVIEW"

    print("Existing invalid catalogue price test passed!")


def test_non_bundle_delivery_is_blocked():

    farmer, catalogue, matches = create_test_data()

    farmer.loc[0, "unit"] = "kg"

    engine = UpdateProposal()

    proposals = engine.generate_proposals(
        farmer,
        catalogue,
        matches,
        stock_semantics_confirmed=True,
    )

    stock = proposals[
        proposals["proposal_type"] == "STOCK"
    ].iloc[0]

    assert stock["validation_status"] == "BLOCKED"

    print("Non-bundle stock blocking test passed!")


def test_stock_semantics_confirmation_required():

    farmer, catalogue, matches = create_test_data()

    engine = UpdateProposal()

    proposals = engine.generate_proposals(
        farmer,
        catalogue,
        matches,
        stock_semantics_confirmed=False,
    )

    stock = proposals[
        proposals["proposal_type"] == "STOCK"
    ].iloc[0]

    assert stock["validation_status"] == "BLOCKED"

    print("Stock semantics confirmation test passed!")


def test_non_exact_matches_are_skipped():

    farmer, catalogue, matches = create_test_data()

    matches.loc[0, "match_status"] = "AMBIGUOUS"

    engine = UpdateProposal()

    proposals = engine.generate_proposals(
        farmer,
        catalogue,
        matches,
        stock_semantics_confirmed=True,
    )

    assert proposals.empty

    print("Non-exact match exclusion test passed!")


def test_proposal_summary():

    farmer, catalogue, matches = create_test_data()

    engine = UpdateProposal()

    proposals = engine.generate_proposals(
        farmer,
        catalogue,
        matches,
        stock_semantics_confirmed=True,
    )

    summary = engine.get_summary(proposals)

    assert summary["total_proposals"] == 2
    assert summary["price_proposals"] == 1
    assert summary["stock_proposals"] == 1
    assert summary["ready_for_review"] == 2
    assert summary["blocked"] == 0
    assert summary["pending_approval"] == 2

    print("Proposal summary test passed!")


def test_invalid_input():

    engine = UpdateProposal()

    with pytest.raises(UpdateProposalError):

        engine.generate_proposals(
            [],
            pd.DataFrame(),
            [],
        )

    print("Invalid input test passed!")


if __name__ == "__main__":

    raise SystemExit(
        pytest.main(["-v", __file__])
    )
