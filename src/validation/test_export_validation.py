
import pandas as pd
import pytest
from openpyxl import Workbook, load_workbook

from src.validation.update_validator import (
    UpdateValidator,
    UpdateValidationError,
)


@pytest.fixture
def workbook_paths(tmp_path):
    input_path = tmp_path / "original.xlsx"
    output_path = tmp_path / "updated.xlsx"

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Products"

    sheet.append([
        "product_id",
        "parent_product_name",
        "child_product_name",
        "item_code",
        "price",
        "mrp_price",
        "stock",
        "quantity",
    ])

    sheet.append([
        1, "Spinach", "Bundle", "22004", 30, 35, 990, 1
    ])
    sheet.append([
        2, "Potato", "1 kg", "22005", 40, 45, 100, 1
    ])

    workbook.save(input_path)
    workbook.close()

    # Simulate approved price and stock updates.
    workbook = load_workbook(input_path)
    sheet = workbook["Products"]

    sheet["E2"] = 32
    sheet["F2"] = 38
    sheet["G2"] = 1035

    workbook.save(output_path)
    workbook.close()

    return input_path, output_path


@pytest.fixture
def approved_proposals():
    return pd.DataFrame([
        {
            "proposal_id": "PRICE-1-0",
            "proposal_type": "PRICE",
            "catalogue_index": 0,
            "item_code": "22004",
            "approval_status": "APPROVED",
            "sale_price": 32,
            "mrp": 38,
            "proposed_stock": None,
            "stock_unit": None,
            "delivered_unit": None,
        },
        {
            "proposal_id": "STOCK-1-0",
            "proposal_type": "STOCK",
            "catalogue_index": 0,
            "item_code": "22004",
            "approval_status": "APPROVED",
            "sale_price": None,
            "mrp": None,
            "proposed_stock": 1035,
            "stock_unit": "bundle",
            "delivered_unit": "bundle",
        },
    ])


def test_valid_export_passes(
    workbook_paths,
    approved_proposals,
):
    input_path, output_path = workbook_paths

    result = UpdateValidator().validate_exported_workbook(
        input_path,
        output_path,
        approved_proposals,
        ["PRICE-1-0", "STOCK-1-0"],
    )

    assert result["status"] == "PASSED"
    assert result["valid"] is True
    assert result["issue_count"] == 0


def test_unapproved_cell_change_fails(
    workbook_paths,
    approved_proposals,
):
    input_path, output_path = workbook_paths

    workbook = load_workbook(output_path)
    workbook["Products"]["E3"] = 999
    workbook.save(output_path)
    workbook.close()

    result = UpdateValidator().validate_exported_workbook(
        input_path,
        output_path,
        approved_proposals,
        ["PRICE-1-0", "STOCK-1-0"],
    )

    assert result["status"] == "FAILED"
    assert any(
        "unexpected change" in issue.lower()
        for issue in result["issues"]
    )


def test_incorrect_exported_price_fails(
    workbook_paths,
    approved_proposals,
):
    input_path, output_path = workbook_paths

    workbook = load_workbook(output_path)
    workbook["Products"]["E2"] = 999
    workbook.save(output_path)
    workbook.close()

    result = UpdateValidator().validate_exported_workbook(
        input_path,
        output_path,
        approved_proposals,
        ["PRICE-1-0", "STOCK-1-0"],
    )

    assert result["status"] == "FAILED"
    assert any(
        "sale price" in issue.lower()
        for issue in result["issues"]
    )


def test_incorrect_exported_stock_fails(
    workbook_paths,
    approved_proposals,
):
    input_path, output_path = workbook_paths

    workbook = load_workbook(output_path)
    workbook["Products"]["G2"] = 500
    workbook.save(output_path)
    workbook.close()

    result = UpdateValidator().validate_exported_workbook(
        input_path,
        output_path,
        approved_proposals,
        ["PRICE-1-0", "STOCK-1-0"],
    )

    assert result["status"] == "FAILED"
    assert any(
        "exported stock" in issue.lower()
        for issue in result["issues"]
    )


def test_non_bundle_stock_proposal_fails(
    workbook_paths,
    approved_proposals,
):
    input_path, output_path = workbook_paths

    proposals = approved_proposals.copy()
    proposals.loc[1, "delivered_unit"] = "kg"

    result = UpdateValidator().validate_exported_workbook(
        input_path,
        output_path,
        proposals,
        ["PRICE-1-0", "STOCK-1-0"],
    )

    assert result["status"] == "FAILED"
    assert any(
        "delivered unit must be bundle" in issue.lower()
        for issue in result["issues"]
    )


def test_unknown_approved_id_fails(
    workbook_paths,
    approved_proposals,
):
    input_path, output_path = workbook_paths

    result = UpdateValidator().validate_exported_workbook(
        input_path,
        output_path,
        approved_proposals,
        ["UNKNOWN-ID"],
    )

    assert result["status"] == "FAILED"
    assert any(
        "unknown approved proposal ids" in issue.lower()
        for issue in result["issues"]
    )


def test_original_workbook_remains_unchanged(
    workbook_paths,
    approved_proposals,
):
    input_path, output_path = workbook_paths

    workbook = load_workbook(input_path)
    original_values = [
        [cell.value for cell in row]
        for row in workbook["Products"].iter_rows()
    ]
    workbook.close()

    UpdateValidator().validate_exported_workbook(
        input_path,
        output_path,
        approved_proposals,
        ["PRICE-1-0", "STOCK-1-0"],
    )

    workbook = load_workbook(input_path)
    final_values = [
        [cell.value for cell in row]
        for row in workbook["Products"].iter_rows()
    ]
    workbook.close()

    assert original_values == final_values


def test_missing_output_workbook_raises_error(
    workbook_paths,
    approved_proposals,
):
    input_path, output_path = workbook_paths
    output_path.unlink()

    with pytest.raises(UpdateValidationError):
        UpdateValidator().validate_exported_workbook(
            input_path,
            output_path,
            approved_proposals,
            ["PRICE-1-0", "STOCK-1-0"],
        )
