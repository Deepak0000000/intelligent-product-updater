
import pandas as pd
import pytest

from src.services.approval_service import (
    ApprovalService,
    ApprovalServiceError,
)


@pytest.fixture
def service():
    return ApprovalService()


@pytest.fixture
def proposals():
    return pd.DataFrame([
        {
            "proposal_id": "PRICE-1-87",
            "proposal_type": "PRICE",
            "item_code": "22004",
            "product_name": "Spinach",
            "old_value": {"sale_price": 40, "mrp": 50},
            "new_value": {"sale_price": 45, "mrp": 55},
            "validation_status": "READY_FOR_REVIEW",
            "approval_status": "PENDING",
            "message": "Price update ready for review.",
        },
        {
            "proposal_id": "STOCK-1-87",
            "proposal_type": "STOCK",
            "item_code": "22004",
            "product_name": "Spinach",
            "old_value": 990,
            "new_value": 1035,
            "validation_status": "READY_FOR_REVIEW",
            "approval_status": "PENDING",
            "message": "Stock update ready for review.",
        },
        {
            "proposal_id": "PRICE-2-90",
            "proposal_type": "PRICE",
            "item_code": "ITEM002",
            "product_name": "Tomato",
            "old_value": {"sale_price": 20, "mrp": 25},
            "new_value": {"sale_price": 30, "mrp": 35},
            "validation_status": "BLOCKED",
            "approval_status": "BLOCKED",
            "message": "Existing catalogue validation issue.",
        },
    ])


def test_get_reviewable_proposals(service, proposals):
    result = service.get_reviewable_proposals(proposals)

    assert len(result) == 2
    assert set(result["proposal_id"]) == {
        "PRICE-1-87",
        "STOCK-1-87",
    }


def test_approve_selected_proposal(service, proposals):
    result = service.approve_proposals(
        proposals,
        ["PRICE-1-87"],
    )

    assert result.loc[
        result["proposal_id"] == "PRICE-1-87",
        "approval_status",
    ].iloc[0] == "APPROVED"

    assert result.loc[
        result["proposal_id"] == "STOCK-1-87",
        "approval_status",
    ].iloc[0] == "PENDING"


def test_blocked_proposal_cannot_be_approved(service, proposals):
    with pytest.raises(ApprovalServiceError):
        service.approve_proposals(
            proposals,
            ["PRICE-2-90"],
        )


def test_unknown_proposal_id_rejected(service, proposals):
    with pytest.raises(ApprovalServiceError):
        service.approve_proposals(
            proposals,
            ["UNKNOWN-001"],
        )


def test_duplicate_approval_ids_rejected(service, proposals):
    with pytest.raises(ApprovalServiceError):
        service.approve_proposals(
            proposals,
            ["PRICE-1-87", "PRICE-1-87"],
        )


def test_original_proposals_remain_unchanged(service, proposals):
    original = proposals.copy(deep=True)

    service.approve_proposals(
        proposals,
        ["PRICE-1-87"],
    )

    pd.testing.assert_frame_equal(proposals, original)


def test_get_approved_proposal_ids(service, proposals):
    approved = service.approve_proposals(
        proposals,
        ["PRICE-1-87"],
    )

    result = service.get_approved_proposal_ids(approved)

    assert result == ["PRICE-1-87"]


def test_reject_proposal(service, proposals):
    result = service.reject_proposals(
        proposals,
        ["STOCK-1-87"],
    )

    status = result.loc[
        result["proposal_id"] == "STOCK-1-87",
        "approval_status",
    ].iloc[0]

    assert status == "REJECTED"


def test_approval_summary(service, proposals):
    result = service.approve_proposals(
        proposals,
        ["PRICE-1-87"],
    )

    summary = service.get_summary(result)

    assert summary["total_proposals"] == 3
    assert summary["ready_for_review"] == 2
    assert summary["blocked"] == 1
    assert summary["approved"] == 1
    assert summary["pending"] == 1
