
"""
File Validator Module

Responsibilities:
1. Validate Excel file existence and format.
2. Validate required columns.
3. Check empty records and missing values.
4. Validate numeric fields.
5. Detect duplicate catalogue item codes.

Testing:
- File validation success and failure.
- Required column validation.
- Numeric value validation.
- Empty worksheet and empty row detection.
- Missing required values.
- Duplicate catalogue item codes.
- Negative numeric values.
- Combined file and DataFrame validation.
"""

import logging
from pathlib import Path

import pandas as pd

from src.ingestion.excel_reader import (
    validate_file,
    get_excel_engine,
)


logger = logging.getLogger(__name__)


# Required columns based on the supplied Excel files
REQUIRED_COLUMNS = {
    "catalogue": [
        "product_id",
        "parent_product_name",
        "child_product_name",
        "item_code",
        "price",
        "mrp_price",
        "stock",
        "quantity",
        "unit",
    ],

    "farmer": [
        "Product name",
        "Delivered Qnty",
        "Unit",
        "Pack Size",
        "Sale Price",
        "MRP",
    ],
}


# Numeric fields to validate
NUMERIC_COLUMNS = {
    "catalogue": [
        "price",
        "mrp_price",
        "stock",
        "quantity",
    ],

    "farmer": [
        "Ordered Quantity",
        "Delivered Qnty",
        "Cost Price",
        "Pack Size",
        "Count of Pack",
        "Sale Price",
        "MRP",
    ],
}


class FileValidationError(Exception):
    """Custom exception for file validation failures."""


def validate_excel_file(file_path):
    """
    Validate file existence and actual Excel format.

    Returns:
        Dictionary containing file validation details.
    """

    file_path = Path(file_path)

    try:
        file_path = validate_file(file_path)

        engine = get_excel_engine(file_path)

        # Verify that Pandas can open the workbook
        with pd.ExcelFile(
            file_path,
            engine=engine,
        ) as workbook:

            sheet_names = workbook.sheet_names

        result = {
            "file_name": file_path.name,
            "file_path": str(file_path.resolve()),
            "engine": engine,
            "sheet_names": sheet_names,
            "status": "VALID",
        }

        logger.info(
            "File validation successful: %s",
            file_path.name,
        )

        return result

    except Exception as error:

        logger.error(
            "File validation failed: %s",
            error,
        )

        raise FileValidationError(
            f"Invalid Excel file '{file_path}': {error}"
        ) from error


def validate_required_columns(dataframe, source_type):
    """
    Check whether all required columns are present.

    Column comparison ignores leading/trailing spaces
    and differences in capitalization.
    """

    if source_type not in REQUIRED_COLUMNS:
        raise ValueError(
            f"Unknown source type: {source_type}"
        )

    actual_columns = {
        str(column).strip().casefold(): column
        for column in dataframe.columns
    }

    required_columns = REQUIRED_COLUMNS[source_type]

    missing_columns = [
        column
        for column in required_columns
        if column.strip().casefold() not in actual_columns
    ]

    return {
        "valid": len(missing_columns) == 0,
        "missing_columns": missing_columns,
        "available_columns": dataframe.columns.tolist(),
    }


def validate_numeric_columns(dataframe, source_type):
    """
    Detect invalid values in numeric columns.

    Original DataFrame values are not modified.

    Empty values are ignored here and handled separately
    by required-value validation.
    """

    numeric_columns = NUMERIC_COLUMNS[source_type]

    errors = []

    for column in numeric_columns:

        if column not in dataframe.columns:
            continue

        original_values = dataframe[column]

        # Ignore genuinely empty values
        non_empty = (
            original_values.notna()
            & original_values.astype(str).str.strip().ne("")
        )

        converted = pd.to_numeric(
            original_values,
            errors="coerce",
        )

        invalid_mask = non_empty & converted.isna()

        if invalid_mask.any():

            invalid_rows = (
                dataframe.index[invalid_mask] + 2
            ).tolist()

            errors.append({
                "column": column,
                "invalid_rows": invalid_rows,
                "invalid_count": len(invalid_rows),
            })

    return errors


def validate_dataframe(dataframe, source_type):
    """
    Perform structural and basic data validation.

    Returns:
        Validation report dictionary.
    """

    # Validate source type
    if source_type not in REQUIRED_COLUMNS:
        raise ValueError(
            "source_type must be 'catalogue' or 'farmer'"
        )

    # Check DataFrame type before accessing its attributes
    if not isinstance(dataframe, pd.DataFrame):
        raise TypeError(
            "Expected a pandas DataFrame"
        )

    errors = []
    warnings = []

    # Check empty DataFrame
    if dataframe.empty:
        errors.append(
            "The worksheet contains no records."
        )

    # Check missing columns
    column_result = validate_required_columns(
        dataframe,
        source_type,
    )

    if not column_result["valid"]:

        errors.append(
            "Missing required columns: "
            + ", ".join(column_result["missing_columns"])
        )

    # Continue only when required columns exist
    if column_result["valid"]:

        # Check completely empty rows
        empty_rows = dataframe.index[
            dataframe.isna().all(axis=1)
        ].tolist()

        if empty_rows:

            warnings.append({
                "issue": "Completely empty rows",
                "excel_rows": [
                    row + 2 for row in empty_rows
                ],
            })

        # Required field values
        required_value_columns = {
            "catalogue": [
                "product_id",
                "parent_product_name",
                "child_product_name",
                "item_code",
                "price",
                "mrp_price",
                "stock",
                "quantity",
                "unit",
            ],

            "farmer": [
                "Product name",
                "Delivered Qnty",
                "Unit",
                "Pack Size",
                "Sale Price",
                "MRP",
            ],
        }

        for column in required_value_columns[source_type]:

            missing_mask = (
                dataframe[column].isna()
                | dataframe[column].astype(str).str.strip().eq("")
            )

            if missing_mask.any():

                missing_rows = (
                    dataframe.index[missing_mask] + 2
                ).tolist()

                warnings.append({
                    "issue": f"Missing values in {column}",
                    "excel_rows": missing_rows,
                })

        # Check numeric fields
        numeric_errors = validate_numeric_columns(
            dataframe,
            source_type,
        )

        for error in numeric_errors:

            errors.append(
                f"Invalid numeric values in '{error['column']}' "
                f"at Excel rows {error['invalid_rows']}"
            )

        # Check duplicate catalogue item codes
        if source_type == "catalogue":

            duplicate_mask = (
                dataframe["item_code"].notna()
                & dataframe["item_code"].duplicated(keep=False)
            )

            if duplicate_mask.any():

                duplicate_rows = (
                    dataframe.index[duplicate_mask] + 2
                ).tolist()

                warnings.append({
                    "issue": "Duplicate item codes",
                    "excel_rows": duplicate_rows,
                })

        # Check negative numeric values
        for column in NUMERIC_COLUMNS[source_type]:

            if column not in dataframe.columns:
                continue

            values = pd.to_numeric(
                dataframe[column],
                errors="coerce",
            )

            negative_mask = values < 0

            if negative_mask.any():

                negative_rows = (
                    dataframe.index[negative_mask] + 2
                ).tolist()

                warnings.append({
                    "issue": f"Negative values in {column}",
                    "excel_rows": negative_rows,
                })

    # Determine validation status
    status = (
        "INVALID"
        if errors
        else "VALID_WITH_WARNINGS"
        if warnings
        else "VALID"
    )

    report = {
        "source_type": source_type,
        "status": status,
        "total_rows": len(dataframe),
        "total_columns": len(dataframe.columns),
        "errors": errors,
        "warnings": warnings,
    }

    logger.info(
        "%s validation completed: %s",
        source_type,
        status,
    )

    return report


def validate_input_file(file_path, dataframe, source_type):
    """
    Run file-level and DataFrame-level validation together.

    Returns:
        Combined validation report.
    """

    file_report = validate_excel_file(file_path)

    data_report = validate_dataframe(
        dataframe,
        source_type,
    )

    return {
        "file_report": file_report,
        "data_report": data_report,
        "overall_status": data_report["status"],
    }
