
import logging
from pathlib import Path
from unittest.mock import MagicMock

import pandas as pd
import pytest

from src.ingestion.excel_reader import (
    ExcelReaderError,
    get_excel_engine,
    validate_file,
    read_excel_file,
    read_all_sheets,
    get_excel_metadata,
)


# ---------------------------------------------------------
# FIXTURES
# ---------------------------------------------------------

@pytest.fixture
def xlsx_file(tmp_path):
    """Create a real XLSX workbook for testing."""

    file_path = tmp_path / "test.xlsx"

    dataframe = pd.DataFrame({
        "Product": ["Apple", "Banana"],
        "Price": [20, 30],
    })

    with pd.ExcelWriter(file_path, engine="openpyxl") as writer:
        dataframe.to_excel(
            writer,
            sheet_name="Products",
            index=False,
        )

        dataframe.to_excel(
            writer,
            sheet_name="Inventory",
            index=False,
        )

    return file_path


@pytest.fixture
def invalid_file(tmp_path):
    """Create a file with an unsupported binary signature."""

    file_path = tmp_path / "invalid.xlsx"
    file_path.write_bytes(b"INVALID_EXCEL_CONTENT")

    return file_path


@pytest.fixture
def legacy_xls_file(tmp_path):
    """Create a file with the legacy XLS binary signature."""

    file_path = tmp_path / "legacy.xls"

    file_path.write_bytes(
        bytes.fromhex("D0CF11E0A1B11AE1") + b"test content"
    )

    return file_path


# ---------------------------------------------------------
# EXCEL ENGINE DETECTION
# ---------------------------------------------------------

def test_get_excel_engine_detects_xlsx(xlsx_file):

    result = get_excel_engine(xlsx_file)

    assert result == "openpyxl"


def test_get_excel_engine_detects_legacy_xls(legacy_xls_file):

    result = get_excel_engine(legacy_xls_file)

    assert result == "xlrd"


def test_get_excel_engine_rejects_invalid_signature(invalid_file):

    with pytest.raises(
        ExcelReaderError,
        match="Unsupported or invalid Excel file",
    ):
        get_excel_engine(invalid_file)


def test_get_excel_engine_accepts_string_path(xlsx_file):

    result = get_excel_engine(str(xlsx_file))

    assert result == "openpyxl"


def test_get_excel_engine_handles_missing_file(tmp_path):

    file_path = tmp_path / "missing.xlsx"

    with pytest.raises(FileNotFoundError):
        get_excel_engine(file_path)


# ---------------------------------------------------------
# FILE VALIDATION
# ---------------------------------------------------------

def test_validate_file_success(xlsx_file):

    result = validate_file(xlsx_file)

    assert result == xlsx_file
    assert isinstance(result, Path)


def test_validate_file_accepts_string_path(xlsx_file):

    result = validate_file(str(xlsx_file))

    assert result == xlsx_file


def test_validate_file_rejects_missing_file(tmp_path):

    file_path = tmp_path / "missing.xlsx"

    with pytest.raises(
        FileNotFoundError,
        match="Excel file not found",
    ):
        validate_file(file_path)


def test_validate_file_rejects_directory(tmp_path):

    with pytest.raises(
        ExcelReaderError,
        match="Path is not a file",
    ):
        validate_file(tmp_path)


def test_validate_file_rejects_invalid_excel(invalid_file):

    with pytest.raises(ExcelReaderError):
        validate_file(invalid_file)


# ---------------------------------------------------------
# SINGLE WORKSHEET READING
# ---------------------------------------------------------

def test_read_excel_file_success(xlsx_file):

    result = read_excel_file(xlsx_file)

    assert isinstance(result, pd.DataFrame)
    assert len(result) == 2
    assert list(result.columns) == ["Product", "Price"]


def test_read_excel_file_reads_named_sheet(xlsx_file):

    result = read_excel_file(
        xlsx_file,
        sheet_name="Inventory",
    )

    assert isinstance(result, pd.DataFrame)
    assert len(result) == 2
    assert "Product" in result.columns


def test_read_excel_file_reads_sheet_by_index(xlsx_file):

    result = read_excel_file(
        xlsx_file,
        sheet_name=1,
    )

    assert isinstance(result, pd.DataFrame)
    assert len(result) == 2


def test_read_excel_file_missing_file(tmp_path):

    file_path = tmp_path / "missing.xlsx"

    with pytest.raises(FileNotFoundError):
        read_excel_file(file_path)


def test_read_excel_file_wraps_pandas_errors(
    xlsx_file,
    monkeypatch,
):

    def raise_error(*args, **kwargs):
        raise ValueError("Simulated pandas reading error")

    monkeypatch.setattr(
        pd,
        "read_excel",
        raise_error,
    )

    with pytest.raises(
        ExcelReaderError,
        match="Could not read",
    ):
        read_excel_file(xlsx_file)


def test_read_excel_file_logs_reading_failure(
    xlsx_file,
    monkeypatch,
    caplog,
):

    def raise_error(*args, **kwargs):
        raise ValueError("Simulated reading failure")

    monkeypatch.setattr(
        pd,
        "read_excel",
        raise_error,
    )

    with caplog.at_level(logging.ERROR):
        with pytest.raises(ExcelReaderError):
            read_excel_file(xlsx_file)

    assert "Excel reading failed" in caplog.text


# ---------------------------------------------------------
# READING ALL WORKSHEETS
# ---------------------------------------------------------

def test_read_all_sheets_success(xlsx_file):

    result = read_all_sheets(xlsx_file)

    assert isinstance(result, dict)
    assert "Products" in result
    assert "Inventory" in result

    assert isinstance(result["Products"], pd.DataFrame)
    assert isinstance(result["Inventory"], pd.DataFrame)


def test_read_all_sheets_returns_correct_data(xlsx_file):

    result = read_all_sheets(xlsx_file)

    assert len(result["Products"]) == 2
    assert len(result["Inventory"]) == 2


def test_read_all_sheets_missing_file(tmp_path):

    file_path = tmp_path / "missing.xlsx"

    with pytest.raises(FileNotFoundError):
        read_all_sheets(file_path)


def test_read_all_sheets_wraps_pandas_errors(
    xlsx_file,
    monkeypatch,
):

    def raise_error(*args, **kwargs):
        raise ValueError("Simulated worksheet error")

    monkeypatch.setattr(
        pd,
        "read_excel",
        raise_error,
    )

    with pytest.raises(
        ExcelReaderError,
        match="Could not read worksheets",
    ):
        read_all_sheets(xlsx_file)


def test_read_all_sheets_logs_failure(
    xlsx_file,
    monkeypatch,
    caplog,
):

    def raise_error(*args, **kwargs):
        raise ValueError("Simulated worksheet failure")

    monkeypatch.setattr(
        pd,
        "read_excel",
        raise_error,
    )

    with caplog.at_level(logging.ERROR):
        with pytest.raises(ExcelReaderError):
            read_all_sheets(xlsx_file)

    assert "Failed to read worksheets" in caplog.text


# ---------------------------------------------------------
# EXCEL METADATA
# ---------------------------------------------------------

def test_get_excel_metadata_success(xlsx_file):

    result = get_excel_metadata(xlsx_file)

    assert result["file_name"] == "test.xlsx"
    assert result["file_extension"] == ".xlsx"
    assert result["actual_engine"] == "openpyxl"
    assert result["sheet_count"] == 2

    assert result["sheet_names"] == [
        "Products",
        "Inventory",
    ]

    assert result["file_path"] == str(
        xlsx_file.resolve()
    )


def test_get_excel_metadata_missing_file(tmp_path):

    file_path = tmp_path / "missing.xlsx"

    with pytest.raises(FileNotFoundError):
        get_excel_metadata(file_path)


def test_get_excel_metadata_wraps_workbook_errors(
    xlsx_file,
    monkeypatch,
):

    def raise_error(*args, **kwargs):
        raise ValueError("Simulated metadata error")

    monkeypatch.setattr(
        pd,
        "ExcelFile",
        raise_error,
    )

    with pytest.raises(
        ExcelReaderError,
        match="Could not retrieve metadata",
    ):
        get_excel_metadata(xlsx_file)


def test_get_excel_metadata_closes_workbook(
    xlsx_file,
    monkeypatch,
):

    mock_workbook = MagicMock()
    mock_workbook.sheet_names = ["Products", "Inventory"]

    mock_excel_file = MagicMock()
    mock_excel_file.__enter__.return_value = mock_workbook

    monkeypatch.setattr(
        pd,
        "ExcelFile",
        lambda *args, **kwargs: mock_excel_file,
    )

    result = get_excel_metadata(xlsx_file)

    assert result["sheet_count"] == 2
    mock_excel_file.__exit__.assert_called_once()
