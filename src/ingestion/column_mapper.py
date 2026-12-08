
"""
Column Mapper Module

Maps supplier Excel column names to standardized
internal field names.
"""

import logging
import re
from pathlib import Path

import pandas as pd
import yaml


logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parents[2]

DEFAULT_MAPPING_FILE = (
    BASE_DIR / "config" / "column_mapping.yaml"
)


# Fields that must be present for each source
REQUIRED_FIELDS = {
    "catalogue": [
        "product_id",
        "item_code",
        "sale_price",
        "mrp",
        "stock_quantity",
        "unit"
    ],

    "farmer": [
        "product_name",
        "delivered_quantity",
        "unit",
        "sale_price",
        "mrp"
    ]
}


class ColumnMappingError(Exception):
    """Raised when column mapping fails."""
    pass


def normalize_column_name(column_name: str) -> str:
    """
    Normalize column names for comparison.

    Examples:
        'Sale Price' -> 'sale_price'
        'Sub-category' -> 'sub_category'
        ' Product name ' -> 'product_name'
    """

    value = str(column_name).strip().casefold()

    value = re.sub(r"[^a-z0-9]+", "_", value)

    return value.strip("_")


def load_mapping_config(
    config_path=DEFAULT_MAPPING_FILE
) -> dict:
    """
    Load column mapping rules from YAML.
    """

    config_path = Path(config_path)

    if not config_path.exists():
        raise FileNotFoundError(
            f"Mapping configuration not found: {config_path}"
        )

    try:
        with open(config_path, "r", encoding="utf-8") as file:
            config = yaml.safe_load(file) or {}

        if not isinstance(config, dict):
            raise ColumnMappingError(
                "Column mapping configuration must be a YAML dictionary."
            )

        return config

    except yaml.YAMLError as error:
        raise ColumnMappingError(
            f"Invalid YAML configuration: {error}"
        ) from error


def map_columns(
    dataframe: pd.DataFrame,
    source_type: str,
    config_path=DEFAULT_MAPPING_FILE
) -> dict:
    """
    Map original DataFrame columns to standardized names.

    Returns:
        Dictionary containing:
        - column_mapping
        - missing_required_fields
        - unmapped_columns
        - ambiguous_fields
        - status
    """

    if source_type not in ("catalogue", "farmer"):
        raise ValueError(
            "source_type must be 'catalogue' or 'farmer'"
        )

    config = load_mapping_config(config_path)

    if source_type not in config:
        raise ColumnMappingError(
            f"No mapping configuration for {source_type}"
        )

    source_rules = config[source_type]

    # Normalize actual Excel column names
    normalized_columns = {}

    for original_column in dataframe.columns:

        normalized = normalize_column_name(original_column)

        normalized_columns.setdefault(
            normalized, []
        ).append(original_column)

    column_mapping = {}
    ambiguous_fields = []

    for standard_field, aliases in source_rules.items():

        if isinstance(aliases, str):
            aliases = [aliases]

        matched_columns = []

        for alias in aliases:

            normalized_alias = normalize_column_name(alias)

            matched_columns.extend(
                normalized_columns.get(normalized_alias, [])
            )

        # Remove duplicate matches while preserving order
        matched_columns = list(dict.fromkeys(matched_columns))

        if len(matched_columns) == 1:

            column_mapping[standard_field] = (
                matched_columns[0]
            )

        elif len(matched_columns) > 1:

            ambiguous_fields.append({
                "field": standard_field,
                "matched_columns": matched_columns
            })

    # Find missing required fields
    missing_required_fields = [
        field
        for field in REQUIRED_FIELDS[source_type]
        if field not in column_mapping
    ]

    # Find source columns that are not mapped
    mapped_original_columns = set(
        column_mapping.values()
    )

    unmapped_columns = [
        column
        for column in dataframe.columns
        if column not in mapped_original_columns
    ]

    if ambiguous_fields:
        status = "AMBIGUOUS"

    elif missing_required_fields:
        status = "INCOMPLETE"

    else:
        status = "SUCCESS"

    result = {
        "source_type": source_type,
        "column_mapping": column_mapping,
        "missing_required_fields": missing_required_fields,
        "unmapped_columns": unmapped_columns,
        "ambiguous_fields": ambiguous_fields,
        "status": status
    }

    logger.info(
        "Column mapping completed for %s: %s",
        source_type,
        status
    )

    return result


def standardize_dataframe(
    dataframe: pd.DataFrame,
    mapping_result: dict
) -> pd.DataFrame:
    """
    Rename mapped columns to standardized internal names.

    Unmapped columns are preserved.
    """

    if mapping_result["status"] != "SUCCESS":
        raise ColumnMappingError(
            "Cannot standardize DataFrame. "
            f"Mapping status: {mapping_result['status']}"
        )

    rename_mapping = {
        original_name: standard_name
        for standard_name, original_name
        in mapping_result["column_mapping"].items()
    }

    standardized_df = dataframe.rename(
        columns=rename_mapping
    ).copy()

    return standardized_df
