
from pathlib import Path

import pandas as pd
import pytest
from openpyxl import Workbook, load_workbook

from src.reporting.excel_exporter import (
    ExcelExporter,
    ExcelExportError,
)


@pytest.fixture
def exporter():
    return ExcelExporter()


@pytest.fixture
def workbook_paths(tmp_path):
    input_path = tmp_path / "product_catalogue.xlsx"
    output_path = tmp_path / "updated_catalogue.xlsx"

    workbook = Workbook()
    worksheet = workbook.active
    worksheet.title = "Products"

    worksheet.append([
        "product_id",
        "parent_product_name",
        "child_product_name",
        "item_code",
        "price",
        "mrp_price",
        "stock",
        "quantity",
        "unit",
    ])

    worksheet.append([
        1,
        "Spinach",
        "Fresh Bundle",
        "22004",
        40,
        50,
        990,
        1,
        "bundle",
    ])

    worksheet.append([
        2,
        "Tomato",
        "Fresh",
        "ITEM002",
        20,
        25,
        100,
        1,
        "kg",
    ])

    workbook.save(input_path)
    workbook.close()

    return input_path, output_path


@pytest.fixture
def proposals():
    return pd.DataFrame([
        {
            "proposal_id": "PRICE-1-0",
            "proposal_type": "PRICE",
            "catalogue_index": 0,
            "item_code": "22004",
            "validation_status": "READY_FOR_REVIEW",
            "approval_status": "APPROVED",
            "old_value": {
                "sale_price": 40,
                "mrp": 50,
            },
            "new_value": {
                "sale_price": 45,
                "mrp": 55,
            },
            "sale_price": 45,
            "mrp": 55,
            "current_stock": None,
            "proposed_stock": None,
            "stock_unit": None,
            "delivered_unit": None,
        },
        {
            "proposal_id": "STOCK-1-0",
            "proposal_type": "STOCK",
            "catalogue_index": 0,
            "item_code": "22004",
            "validation_status": "READY_FOR_REVIEW",
            "approval_status": "APPROVED",
            "old_value": 990,
            "new_value": 1035,
            "sale_price": None,
            "mrp": None,
            "current_stock": 990,
            "proposed_stock": 1035,
            "stock_unit": "bundle",
            "delivered_unit": "bundle",
            "delivered_quantity": 45,
        },
    ])


def test_export_approved_price_and_stock_updates(
    exporter,
    workbook_paths,
    proposals,
):
    input_path, output_path = workbook_paths

    result = exporter.export_approved_updates(
        input_path=input_path,
        output_path=output_path,
        proposals=proposals,
        approved_proposal_ids=[
            "PRICE-1-0",
            "STOCK-1-0",
        ],
    )

    assert result["status"] == "SUCCESS"
    assert result["total_approved_proposals"] == 2
    assert result["export_verified"] is True

    workbook = load_workbook(output_path)
    worksheet = workbook["Products"]

    assert worksheet["E2"].value == 45
    assert worksheet["F2"].value == 55
    assert worksheet["G2"].value == 1035

    workbook.close()


def test_original_workbook_remains_unchanged(
    exporter,
    workbook_paths,
    proposals,
):
    input_path, output_path = workbook_paths

    exporter.export_approved_updates(
        input_path,
        output_path,
        proposals,
        ["PRICE-1-0"],
    )

    workbook = load_workbook(input_path)
    worksheet = workbook["Products"]

    assert worksheet["E2"].value == 40
    assert worksheet["F2"].value == 50
    assert worksheet["G2"].value == 990

    workbook.close()


def test_pending_proposal_cannot_be_exported(
    exporter,
    workbook_paths,
    proposals,
):
    input_path, output_path = workbook_paths

    proposals.loc[
        proposals["proposal_id"] == "PRICE-1-0",
        "approval_status",
    ] = "PENDING"

    with pytest.raises(ExcelExportError):
        exporter.export_approved_updates(
            input_path,
            output_path,
            proposals,
            ["PRICE-1-0"],
        )

    assert not output_path.exists()


def test_blocked_proposal_cannot_be_exported(
    exporter,
    workbook_paths,
    proposals,
):
    input_path, output_path = workbook_paths

    proposals.loc[
        proposals["proposal_id"] == "PRICE-1-0",
        "validation_status",
    ] = "BLOCKED"

    with pytest.raises(ExcelExportError):
        exporter.export_approved_updates(
            input_path,
            output_path,
            proposals,
            ["PRICE-1-0"],
        )


def test_non_bundle_stock_update_is_rejected(
    exporter,
    workbook_paths,
    proposals,
):
    input_path, output_path = workbook_paths

    proposals.loc[
        proposals["proposal_id"] == "STOCK-1-0",
        "delivered_unit",
    ] = "kg"

    with pytest.raises(ExcelExportError):
        exporter.export_approved_updates(
            input_path,
            output_path,
            proposals,
            ["STOCK-1-0"],
        )


def test_stale_price_proposal_is_rejected(
    exporter,
    workbook_paths,
    proposals,
):
    input_path, output_path = workbook_paths

    workbook = load_workbook(input_path)
    workbook["Products"]["E2"] = 42
    workbook.save(input_path)
    workbook.close()

    with pytest.raises(ExcelExportError):
        exporter.export_approved_updates(
            input_path,
            output_path,
            proposals,
            ["PRICE-1-0"],
        )

    assert not output_path.exists()


def test_duplicate_item_code_is_rejected(
    exporter,
    workbook_paths,
    proposals,
):
    input_path, output_path = workbook_paths

    workbook = load_workbook(input_path)
    worksheet = workbook["Products"]

    worksheet["D3"] = "22004"

    workbook.save(input_path)
    workbook.close()

    with pytest.raises(ExcelExportError):
        exporter.export_approved_updates(
            input_path,
            output_path,
            proposals,
            ["PRICE-1-0"],
        )


def test_original_and_output_paths_must_be_different(
    exporter,
    workbook_paths,
    proposals,
):
    input_path, _ = workbook_paths

    with pytest.raises(ExcelExportError):
        exporter.export_approved_updates(
            input_path,
            input_path,
            proposals,
            ["PRICE-1-0"],
        )


def test_unknown_approval_id_is_rejected(
    exporter,
    workbook_paths,
    proposals,
):
    input_path, output_path = workbook_paths

    with pytest.raises(ExcelExportError):
        exporter.export_approved_updates(
            input_path,
            output_path,
            proposals,
            ["UNKNOWN-001"],
        )



def test_existing_output_file_is_never_overwritten(
    exporter,
    workbook_paths,
    proposals,
):
    input_path, output_path = workbook_paths

    original_content = b"IMPORTANT EXISTING FILE"
    output_path.write_bytes(original_content)

    with pytest.raises(ExcelExportError, match="already exists"):
        exporter.export_approved_updates(
            input_path,
            output_path,
            proposals,
            ["PRICE-1-0"],
        )

    assert output_path.read_bytes() == original_content


def test_atomic_publication_refuses_existing_destination(
    tmp_path,
):
    temporary_path = tmp_path / "temporary.xlsx"
    output_path = tmp_path / "existing.xlsx"

    temporary_path.write_bytes(b"NEW EXPORT")
    output_path.write_bytes(b"EXISTING DATA")

    with pytest.raises(ExcelExportError, match="already exists"):
        ExcelExporter._publish_without_overwrite(
            temporary_path,
            output_path,
        )

    assert output_path.read_bytes() == b"EXISTING DATA"
    assert temporary_path.exists()

    temporary_path.unlink()


def test_temporary_file_is_cleaned_after_publication_failure(
    exporter,
    workbook_paths,
    proposals,
    monkeypatch,
):
    input_path, output_path = workbook_paths

    def simulate_publication_failure(temporary_path, destination_path):
        raise ExcelExportError("Simulated publication failure.")

    monkeypatch.setattr(
        exporter,
        "_publish_without_overwrite",
        simulate_publication_failure,
    )

    with pytest.raises(
        ExcelExportError,
        match="Simulated publication failure",
    ):
        exporter.export_approved_updates(
            input_path,
            output_path,
            proposals,
            ["PRICE-1-0"],
        )

    assert not output_path.exists()

    temporary_files = list(
        output_path.parent.glob("catalogue_export_*.xlsx")
    )

    assert temporary_files == []
