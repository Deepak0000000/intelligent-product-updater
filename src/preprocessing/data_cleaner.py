
import pandas as pd

from src.preprocessing.text_normalizer import (
    normalize_product_dataframe,
    normalize_product_name
)
from src.preprocessing.unit_normalizer import normalize_unit_dataframe
from src.preprocessing.synonym_manager import SynonymManager


MISSING_TEXT_VALUES = {
    "",
    "-",
    "na",
    "n/a",
    "none",
    "null",
    "nan"
}


class DataCleaner:

    def __init__(self):
        self.synonym_manager = SynonymManager()

    @staticmethod
    def is_missing_text(value):

        if pd.isna(value):
            return True

        normalized = str(value).strip().casefold()

        return normalized in MISSING_TEXT_VALUES

    def _canonicalize(self, value):

        normalized = normalize_product_name(value)

        return self.synonym_manager.get_canonical_name(
            normalized
        )

    def clean_dataframe(
        self,
        dataframe,
        product_name_column="product_name",
        unit_column="unit",
        fallback_name_column=None
    ):

        if product_name_column not in dataframe.columns:
            raise ValueError(
                f"Product name column '{product_name_column}' not found"
            )

        if unit_column not in dataframe.columns:
            raise ValueError(
                f"Unit column '{unit_column}' not found"
            )

        result = dataframe.copy()

        primary_missing = result[
            product_name_column
        ].apply(self.is_missing_text)

        # Use fallback only when the primary name is missing.
        if (
            fallback_name_column
            and fallback_name_column in result.columns
        ):

            result["matching_product_name"] = (
                result[product_name_column].where(
                    ~primary_missing,
                    result[fallback_name_column]
                )
            )

            fallback_missing = result[
                fallback_name_column
            ].apply(self.is_missing_text)

            result.loc[
                primary_missing & fallback_missing,
                "matching_product_name"
            ] = ""

        else:

            result["matching_product_name"] = (
                result[product_name_column]
            )

        # Normalize the effective matching name.
        result = normalize_product_dataframe(
            result,
            product_name_column="matching_product_name"
        )

        # Normalize units.
        result = normalize_unit_dataframe(
            result,
            unit_column=unit_column
        )

        # Resolve synonyms for the effective name.
        result["canonical_product_name"] = (
            result["normalized_product_name"].apply(
                self.synonym_manager.get_canonical_name
            )
        )

        result["product_name_missing"] = primary_missing

        result["matching_name_missing"] = (
            result["normalized_product_name"].eq("")
        )

        result["used_parent_fallback"] = (
            primary_missing
            & ~result["matching_name_missing"]
        )

        result["unit_missing"] = (
            result[unit_column].apply(self.is_missing_text)
        )

        result["requires_review"] = (
            result["matching_name_missing"]
            | result["unit_missing"]
        )

        return result

    def clean_catalogue(self, dataframe):
        """
        Clean catalogue data while keeping parent identity
        and child variant in separate columns.
        """

        required_columns = {
            "parent_product_name",
            "child_product_name",
            "unit"
        }

        missing_columns = required_columns - set(dataframe.columns)

        if missing_columns:
            raise ValueError(
                f"Catalogue is missing columns: {sorted(missing_columns)}"
            )

        # Keep the existing cleaning behavior for compatibility.
        result = self.clean_dataframe(
            dataframe,
            product_name_column="child_product_name",
            unit_column="unit",
            fallback_name_column="parent_product_name"
        )

        # -------------------------------------------------
        # Parent product identity
        # -------------------------------------------------

        result["normalized_parent_name"] = (
            result["parent_product_name"].apply(
                normalize_product_name
            )
        )

        result["canonical_parent_name"] = (
            result["normalized_parent_name"].apply(
                self.synonym_manager.get_canonical_name
            )
        )

        # -------------------------------------------------
        # Child product variant
        # -------------------------------------------------

        result["normalized_child_name"] = (
            result["child_product_name"].apply(
                lambda value: (
                    ""
                    if self.is_missing_text(value)
                    else normalize_product_name(value)
                )
            )
        )

        result["canonical_child_name"] = (
            result["normalized_child_name"].apply(
                self.synonym_manager.get_canonical_name
            )
        )

        # For catalogue records, canonical_product_name now
        # represents the parent product identity.
        result["canonical_product_name"] = (
            result["canonical_parent_name"]
        )

        # Parent and child are now independently available.
        result["parent_name_missing"] = (
            result["canonical_parent_name"].eq("")
        )

        result["child_variant_missing"] = (
            result["normalized_child_name"].eq("")
        )

        # A missing child variant is not automatically an error.
        # A missing parent identity or unit needs review.
        result["requires_review"] = (
            result["parent_name_missing"]
            | result["unit_missing"]
        )

        return result

    def clean_farmer_extract(self, dataframe):

        result = self.clean_dataframe(
            dataframe,
            product_name_column="product_name",
            unit_column="unit"
        )

        # Explicit farmer-side identity field.
        result["canonical_farmer_name"] = (
            result["canonical_product_name"]
        )

        return result
