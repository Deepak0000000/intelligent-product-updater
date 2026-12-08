
"""
Business Validator

Checks catalogue and farmer business rules.
Catalogue stock is measured in bundles.
"""

import math
import pandas as pd


class BusinessValidationError(Exception):
    """Raised when business validation cannot be performed."""


class BusinessValidator:

    @staticmethod
    def _number(value):
        try:
            number = float(value)
            if math.isfinite(number):
                return number
        except (TypeError, ValueError):
            pass
        return None

    @staticmethod
    def _missing(value):
        if value is None:
            return True
        try:
            return bool(pd.isna(value))
        except (TypeError, ValueError):
            return False

    @staticmethod
    def _find_column(df, alternatives):
        for column in alternatives:
            if column in df.columns:
                return column
        return None

    @staticmethod
    def _report(issues):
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

    def validate_catalogue(self, catalogue_df):
        if not isinstance(catalogue_df, pd.DataFrame):
            raise BusinessValidationError(
                "Catalogue must be a pandas DataFrame."
            )

        issues = []

        if catalogue_df.empty:
            issues.append({
                "row_index": None,
                "field": None,
                "code": "EMPTY_DATASET",
                "severity": "ERROR",
                "message": "Catalogue contains no records.",
            })
            return self._report(issues)

        columns = {
            "sale_price": self._find_column(
                catalogue_df, ["sale_price", "price"]
            ),
            "mrp": self._find_column(
                catalogue_df, ["mrp", "mrp_price"]
            ),
            "stock": self._find_column(
                catalogue_df, ["stock_quantity", "stock"]
            ),
            "item_code": self._find_column(
                catalogue_df, ["item_code"]
            ),
        }

        for field, column in columns.items():
            if column is None:
                issues.append({
                    "row_index": None,
                    "field": field,
                    "code": "MISSING_REQUIRED_COLUMN",
                    "severity": "ERROR",
                    "message": f"Missing required field: {field}.",
                })

        if any(column is None for column in columns.values()):
            return self._report(issues)

        for index, row in catalogue_df.iterrows():

            sale_price = self._number(
                row[columns["sale_price"]]
            )
            mrp = self._number(
                row[columns["mrp"]]
            )
            stock = self._number(
                row[columns["stock"]]
            )

            if sale_price is not None and sale_price < 0:
                issues.append({
                    "row_index": index,
                    "field": columns["sale_price"],
                    "code": "NEGATIVE_SALE_PRICE",
                    "severity": "ERROR",
                    "message": "Sale price cannot be negative.",
                })

            if mrp is not None and mrp < 0:
                issues.append({
                    "row_index": index,
                    "field": columns["mrp"],
                    "code": "NEGATIVE_MRP",
                    "severity": "ERROR",
                    "message": "MRP cannot be negative.",
                })

            if (
                sale_price is not None
                and mrp is not None
                and sale_price >= 0
                and mrp >= 0
                and sale_price > mrp
            ):
                issues.append({
                    "row_index": index,
                    "field": columns["sale_price"],
                    "code": "SALE_PRICE_ABOVE_MRP",
                    "severity": "ERROR",
                    "message": "Sale price cannot exceed MRP.",
                })

            if stock is not None and stock < 0:
                issues.append({
                    "row_index": index,
                    "field": columns["stock"],
                    "code": "NEGATIVE_STOCK",
                    "severity": "ERROR",
                    "message": "Bundle stock cannot be negative.",
                })

        # Duplicate item codes are warnings, not automatic deletions.
        codes = catalogue_df[columns["item_code"]]

        valid_codes = codes[
            codes.notna()
            & codes.astype(str).str.strip().ne("")
        ]

        duplicate_indices = valid_codes[
            valid_codes.duplicated(keep=False)
        ].index

        for index in duplicate_indices:
            issues.append({
                "row_index": index,
                "field": columns["item_code"],
                "code": "DUPLICATE_ITEM_CODE",
                "severity": "WARNING",
                "message": (
                    "Duplicate item code detected. "
                    "Manual investigation is required."
                ),
            })

        return self._report(issues)

    def validate_farmer_extract(self, farmer_df):
        if not isinstance(farmer_df, pd.DataFrame):
            raise BusinessValidationError(
                "Farmer extract must be a pandas DataFrame."
            )

        issues = []

        if farmer_df.empty:
            issues.append({
                "row_index": None,
                "field": None,
                "code": "EMPTY_DATASET",
                "severity": "ERROR",
                "message": "Farmer extract contains no records.",
            })
            return self._report(issues)

        column = self._find_column(
            farmer_df,
            ["delivered_quantity"],
        )

        if column is None:
            issues.append({
                "row_index": None,
                "field": "delivered_quantity",
                "code": "MISSING_REQUIRED_COLUMN",
                "severity": "ERROR",
                "message": "Delivered quantity column is missing.",
            })
            return self._report(issues)

        for index, row in farmer_df.iterrows():

            quantity = self._number(row[column])

            if quantity is not None and quantity < 0:
                issues.append({
                    "row_index": index,
                    "field": column,
                    "code": "NEGATIVE_DELIVERED_QUANTITY",
                    "severity": "ERROR",
                    "message": "Delivered quantity cannot be negative.",
                })

            elif quantity == 0:
                issues.append({
                    "row_index": index,
                    "field": column,
                    "code": "ZERO_DELIVERED_QUANTITY",
                    "severity": "WARNING",
                    "message": (
                        "Delivered quantity is zero. "
                        "No stock increase should be generated."
                    ),
                })

        return self._report(issues)
