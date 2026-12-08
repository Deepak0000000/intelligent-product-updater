
"""
Schema Validator

Checks the structure and basic data types of catalogue
and farmer extract DataFrames.
"""

import math
import pandas as pd


class SchemaValidationError(Exception):
    """Raised when schema validation cannot be performed."""


class SchemaValidator:

    CATALOGUE_COLUMNS = {
        "parent_product_name": [
            "parent_product_name",
            "canonical_parent_name",
        ],
        "item_code": ["item_code"],
        "sale_price": ["sale_price", "price"],
        "mrp": ["mrp", "mrp_price"],
        "stock": ["stock_quantity", "stock"],
        "unit": ["normalized_unit", "unit"],
    }

    FARMER_COLUMNS = {
        "product_name": [
            "canonical_farmer_name",
            "product_name",
        ],
        "delivered_quantity": ["delivered_quantity"],
        "unit": ["normalized_unit", "unit"],
    }

    def _report(self, issues):
        errors = sum(
            issue["severity"] == "ERROR"
            for issue in issues
        )
        warnings = sum(
            issue["severity"] == "WARNING"
            for issue in issues
        )

        if errors:
            status = "INVALID"
        elif warnings:
            status = "VALID_WITH_WARNINGS"
        else:
            status = "VALID"

        return {
            "status": status,
            "total_issues": len(issues),
            "error_count": errors,
            "warning_count": warnings,
            "issues": pd.DataFrame(
                issues,
                columns=[
                    "row_index",
                    "field",
                    "code",
                    "severity",
                    "message",
                ],
            ),
        }

    @staticmethod
    def _is_missing(value):
        if value is None:
            return True
        try:
            return bool(pd.isna(value))
        except (TypeError, ValueError):
            return False

    @classmethod
    def _is_finite_number(cls, value):
        if cls._is_missing(value):
            return False

        try:
            number = float(value)
            return math.isfinite(number)
        except (TypeError, ValueError):
            return False

    @staticmethod
    def _find_column(df, alternatives):
        for column in alternatives:
            if column in df.columns:
                return column
        return None

    def _validate(self, df, dataset, required_columns):
        if not isinstance(df, pd.DataFrame):
            raise SchemaValidationError(
                f"{dataset} must be a pandas DataFrame."
            )

        issues = []

        if df.empty:
            issues.append({
                "row_index": None,
                "field": None,
                "code": "EMPTY_DATASET",
                "severity": "ERROR",
                "message": f"{dataset} contains no records.",
            })
            return self._report(issues)

        resolved = {}

        for field, alternatives in required_columns.items():
            column = self._find_column(df, alternatives)
            resolved[field] = column

            if column is None:
                issues.append({
                    "row_index": None,
                    "field": field,
                    "code": "MISSING_REQUIRED_COLUMN",
                    "severity": "ERROR",
                    "message": f"Required column '{field}' is missing.",
                })

        if any(column is None for column in resolved.values()):
            return self._report(issues)

        name_field = (
            "parent_product_name"
            if dataset == "catalogue"
            else "product_name"
        )

        for index, row in df.iterrows():

            # Product name
            name = row[resolved[name_field]]

            if self._is_missing(name) or not str(name).strip():
                issues.append({
                    "row_index": index,
                    "field": resolved[name_field],
                    "code": "MISSING_PRODUCT_NAME",
                    "severity": "ERROR",
                    "message": "Product name is missing.",
                })

            # Unit
            unit = row[resolved["unit"]]

            if self._is_missing(unit) or not str(unit).strip():
                issues.append({
                    "row_index": index,
                    "field": resolved["unit"],
                    "code": "MISSING_UNIT",
                    "severity": "ERROR",
                    "message": "Unit is missing.",
                })

            # Catalogue item code
            if dataset == "catalogue":
                item_code = row[resolved["item_code"]]

                if (
                    self._is_missing(item_code)
                    or not str(item_code).strip()
                ):
                    issues.append({
                        "row_index": index,
                        "field": resolved["item_code"],
                        "code": "MISSING_ITEM_CODE",
                        "severity": "ERROR",
                        "message": "Item code is missing.",
                    })

            # Numeric fields
            numeric_fields = (
                ["sale_price", "mrp", "stock"]
                if dataset == "catalogue"
                else ["delivered_quantity"]
            )

            for field in numeric_fields:
                value = row[resolved[field]]

                if not self._is_finite_number(value):
                    issues.append({
                        "row_index": index,
                        "field": resolved[field],
                        "code": "INVALID_NUMERIC_VALUE",
                        "severity": "ERROR",
                        "message": f"{field} must be a finite number.",
                    })

        return self._report(issues)

    def validate_catalogue(self, catalogue_df):
        return self._validate(
            catalogue_df,
            "catalogue",
            self.CATALOGUE_COLUMNS,
        )

    def validate_farmer_extract(self, farmer_df):
        return self._validate(
            farmer_df,
            "farmer",
            self.FARMER_COLUMNS,
        )
