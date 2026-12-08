
import pandas as pd
import pytest

from pathlib import Path
from unittest.mock import MagicMock

from src.ingestion import file_validator

from src.ingestion.file_validator import (
    FileValidationError,
    validate_excel_file,
    validate_required_columns,
    validate_numeric_columns,
    validate_dataframe,
    validate_input_file,
)


@pytest.fixture
def valid_catalogue_df():

    return pd.DataFrame({
        "product_id": [1, 2],
        "parent_product_name": ["Apple", "Banana"],
        "child_product_name": ["Red Apple", "Yellow Banana"],
        "item_code": [1001, 1002],
        "price": [20, 30],
        "mrp_price": [25, 40],
        "stock": [10, 20],
        "quantity": [5, 10],
        "unit": ["Piece", "Piece"],
    })


@pytest.fixture
def valid_farmer_df():

    return pd.DataFrame({
        "Product name": ["Apple", "Banana"],
        "Delivered Qnty": [10, 20],
        "Unit": ["Piece", "Piece"],
        "Pack Size": [1, 1],
        "Sale Price": [20, 30],
        "MRP": [25, 40],
    })


# ---------------------------------------------------------
# REQUIRED COLUMN VALIDATION
# ---------------------------------------------------------

def test_validate_required_columns_success(valid_catalogue_df):

    result = validate_required_columns(
        valid_catalogue_df,
        "catalogue",
    )

    assert result["valid"] is True
    assert result["missing_columns"] == []


def test_validate_required_columns_ignores_case_and_spaces(
    valid_catalogue_df,
):

    dataframe = valid_catalogue_df.copy()

    dataframe.columns = [
        f"  {column.upper()}  "
        for column in dataframe.columns
    ]

    result = validate_required_columns(
        dataframe,
        "catalogue",
    )

    assert result["valid"] is True
    assert result["missing_columns"] == []


def test_validate_required_columns_detects_missing_columns(
    valid_catalogue_df,
):

    dataframe = valid_catalogue_df.drop(
        columns=["price", "unit"]
    )

    result = validate_required_columns(
        dataframe,
        "catalogue",
    )

    assert result["valid"] is False
    assert "price" in result["missing_columns"]
    assert "unit" in result["missing_columns"]


def test_validate_required_columns_rejects_unknown_source(
    valid_catalogue_df,
):

    with pytest.raises(ValueError):
        validate_required_columns(
            valid_catalogue_df,
            "unknown",
        )


# ---------------------------------------------------------
# NUMERIC COLUMN VALIDATION
# ---------------------------------------------------------

def test_validate_numeric_columns_detects_invalid_values(
    valid_catalogue_df,
):

    dataframe = valid_catalogue_df.copy()

    dataframe["price"] = dataframe["price"].astype("object")
    dataframe.loc[1, "price"] = "invalid"

    errors = validate_numeric_columns(
        dataframe,
        "catalogue",
    )

    assert len(errors) == 1
    assert errors[0]["column"] == "price"
    assert errors[0]["invalid_rows"] == [3]
    assert errors[0]["invalid_count"] == 1


def test_validate_numeric_columns_ignores_empty_values(
    valid_catalogue_df,
):

    dataframe = valid_catalogue_df.copy()

    dataframe["price"] = dataframe["price"].astype("object")

    dataframe.loc[0, "price"] = None
    dataframe.loc[1, "price"] = ""

    errors = validate_numeric_columns(
        dataframe,
        "catalogue",
    )

    assert errors == []


def test_validate_numeric_columns_skips_missing_columns(
    valid_catalogue_df,
):

    dataframe = valid_catalogue_df.drop(
        columns=["price"]
    )

    errors = validate_numeric_columns(
        dataframe,
        "catalogue",
    )

    assert errors == []


# ---------------------------------------------------------
# DATAFRAME VALIDATION
# ---------------------------------------------------------

def test_validate_dataframe_rejects_non_dataframe():

    with pytest.raises(TypeError):
        validate_dataframe(
            ["invalid"],
            "catalogue",
        )


def test_validate_dataframe_detects_empty_worksheet():

    dataframe = pd.DataFrame()

    report = validate_dataframe(
        dataframe,
        "catalogue",
    )

    assert report["status"] == "INVALID"

    assert (
        "The worksheet contains no records."
        in report["errors"]
    )


def test_validate_dataframe_detects_missing_required_columns(
    valid_catalogue_df,
):

    dataframe = valid_catalogue_df.drop(
        columns=["price"]
    )

    report = validate_dataframe(
        dataframe,
        "catalogue",
    )

    assert report["status"] == "INVALID"

    assert any(
        "price" in error
        for error in report["errors"]
    )


def test_validate_dataframe_detects_empty_rows(
    valid_catalogue_df,
):

    empty_row = pd.DataFrame([
        {
            column: None
            for column in valid_catalogue_df.columns
        }
    ])

    dataframe = pd.concat(
        [valid_catalogue_df, empty_row],
        ignore_index=True,
    )

    report = validate_dataframe(
        dataframe,
        "catalogue",
    )

    assert report["status"] == "VALID_WITH_WARNINGS"

    assert any(
        warning["issue"] == "Completely empty rows"
        for warning in report["warnings"]
    )


def test_validate_dataframe_detects_missing_required_values(
    valid_catalogue_df,
):

    dataframe = valid_catalogue_df.copy()

    dataframe.loc[0, "parent_product_name"] = None

    report = validate_dataframe(
        dataframe,
        "catalogue",
    )

    assert report["status"] == "VALID_WITH_WARNINGS"

    assert any(
        "parent_product_name" in warning["issue"]
        for warning in report["warnings"]
    )


def test_validate_dataframe_detects_duplicate_item_codes(
    valid_catalogue_df,
):

    dataframe = valid_catalogue_df.copy()

    dataframe.loc[1, "item_code"] = 1001

    report = validate_dataframe(
        dataframe,
        "catalogue",
    )

    assert report["status"] == "VALID_WITH_WARNINGS"

    assert any(
        warning["issue"] == "Duplicate item codes"
        for warning in report["warnings"]
    )


def test_validate_dataframe_detects_negative_numeric_values(
    valid_catalogue_df,
):

    dataframe = valid_catalogue_df.copy()

    dataframe.loc[0, "price"] = -10

    report = validate_dataframe(
        dataframe,
        "catalogue",
    )

    assert report["status"] == "VALID_WITH_WARNINGS"

    assert any(
        warning["issue"] == "Negative values in price"
        for warning in report["warnings"]
    )


def test_validate_dataframe_detects_invalid_numeric_values(
    valid_catalogue_df,
):

    dataframe = valid_catalogue_df.copy()

    dataframe["mrp_price"] = (
        dataframe["mrp_price"].astype("object")
    )

    dataframe.loc[1, "mrp_price"] = "invalid"

    report = validate_dataframe(
        dataframe,
        "catalogue",
    )

    assert report["status"] == "INVALID"

    assert any(
        "Invalid numeric values in 'mrp_price'"
        in error
        for error in report["errors"]
    )


def test_validate_dataframe_returns_valid_for_clean_data(
    valid_catalogue_df,
):

    report = validate_dataframe(
        valid_catalogue_df,
        "catalogue",
    )

    assert report["status"] == "VALID"
    assert report["errors"] == []
    assert report["warnings"] == []
    assert report["total_rows"] == 2


def test_validate_dataframe_rejects_unknown_source(
    valid_catalogue_df,
):

    with pytest.raises(ValueError):
        validate_dataframe(
            valid_catalogue_df,
            "unknown",
        )


# ---------------------------------------------------------
# EXCEL FILE VALIDATION
# ---------------------------------------------------------

def test_validate_excel_file_success(monkeypatch, tmp_path):

    file_path = tmp_path / "test.xlsx"
    file_path.touch()

    monkeypatch.setattr(
        file_validator,
        "validate_file",
        lambda path: Path(path),
    )

    monkeypatch.setattr(
        file_validator,
        "get_excel_engine",
        lambda path: "openpyxl",
    )

    mock_workbook = MagicMock()
    mock_workbook.sheet_names = ["Products"]

    # Configure the context manager returned by pd.ExcelFile.
    mock_excel_file = MagicMock()
    mock_excel_file.__enter__.return_value = mock_workbook

    monkeypatch.setattr(
        file_validator.pd,
        "ExcelFile",
        lambda *args, **kwargs: mock_excel_file,
    )

    result = validate_excel_file(file_path)

    assert result["status"] == "VALID"
    assert result["file_name"] == "test.xlsx"
    assert result["engine"] == "openpyxl"
    assert result["sheet_names"] == ["Products"]


def test_validate_excel_file_wraps_validation_errors(
    monkeypatch,
    tmp_path,
):

    file_path = tmp_path / "invalid.xlsx"

    monkeypatch.setattr(
        file_validator,
        "validate_file",
        lambda path: (_ for _ in ()).throw(
            ValueError("File does not exist")
        ),
    )

    with pytest.raises(FileValidationError):
        validate_excel_file(file_path)


def test_validate_excel_file_wraps_excel_open_errors(
    monkeypatch,
    tmp_path,
):

    file_path = tmp_path / "invalid.xlsx"
    file_path.touch()

    monkeypatch.setattr(
        file_validator,
        "validate_file",
        lambda path: Path(path),
    )

    monkeypatch.setattr(
        file_validator,
        "get_excel_engine",
        lambda path: "openpyxl",
    )

    monkeypatch.setattr(
        file_validator.pd,
        "ExcelFile",
        MagicMock(
            side_effect=ValueError("Invalid workbook")
        ),
    )

    with pytest.raises(FileValidationError):
        validate_excel_file(file_path)


# ---------------------------------------------------------
# COMBINED INPUT FILE VALIDATION
# ---------------------------------------------------------

def test_validate_input_file_combines_reports(
    monkeypatch,
    valid_catalogue_df,
    tmp_path,
):

    file_report = {
        "file_name": "catalogue.xlsx",
        "status": "VALID",
    }

    data_report = {
        "source_type": "catalogue",
        "status": "VALID",
        "errors": [],
        "warnings": [],
    }

    monkeypatch.setattr(
        file_validator,
        "validate_excel_file",
        lambda path: file_report,
    )

    monkeypatch.setattr(
        file_validator,
        "validate_dataframe",
        lambda dataframe, source_type: data_report,
    )

    result = validate_input_file(
        tmp_path / "catalogue.xlsx",
        valid_catalogue_df,
        "catalogue",
    )

    assert result["file_report"] == file_report
    assert result["data_report"] == data_report
    assert result["overall_status"] == "VALID"


def test_validate_input_file_preserves_dataframe_validation_status(
    monkeypatch,
    valid_catalogue_df,
    tmp_path,
):

    file_report = {
        "file_name": "catalogue.xlsx",
        "status": "VALID",
    }

    data_report = {
        "source_type": "catalogue",
        "status": "VALID_WITH_WARNINGS",
        "errors": [],
        "warnings": [
            {
                "issue": "Duplicate item codes",
                "excel_rows": [2, 3],
            }
        ],
    }

    monkeypatch.setattr(
        file_validator,
        "validate_excel_file",
        lambda path: file_report,
    )

    monkeypatch.setattr(
        file_validator,
        "validate_dataframe",
        lambda dataframe, source_type: data_report,
    )

    result = validate_input_file(
        tmp_path / "catalogue.xlsx",
        valid_catalogue_df,
        "catalogue",
    )

    assert result["overall_status"] == "VALID_WITH_WARNINGS"

    assert result["data_report"]["warnings"] == (
        data_report["warnings"]
    )
