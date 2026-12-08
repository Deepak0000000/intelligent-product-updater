
"""
Stock Calculator Module

Calculates proposed inventory changes.

Safety:
    - Only confirmed exact matches are accepted.
    - Delivered quantity must be positive.
    - Units must be compatible.
    - Original stock is never modified.
    - Stock calculations require explicit confirmation
      of stock semantics.
"""

import math
import pandas as pd

from src.inventory.unit_converter import (
    UnitConverter,
    UnitConversionError,
)


class StockCalculationError(Exception):
    """Raised when stock calculation is invalid."""
    pass


class StockCalculator:
    """Calculates safe proposed stock updates."""

    @staticmethod
    def _validate_quantity(value, field_name):
        """Validate a finite positive numeric quantity."""

        try:
            number = float(value)
        except (TypeError, ValueError):
            raise StockCalculationError(
                f"{field_name} must be a valid number."
            )

        if not math.isfinite(number) or number <= 0:
            raise StockCalculationError(
                f"{field_name} must be greater than zero."
            )

        return number

    @classmethod
    def calculate_proposed_stock(
        cls,
        current_stock,
        delivered_quantity,
        stock_unit,
        delivered_unit,
        stock_semantics_confirmed=False,
    ):
        """
        Calculate a proposed stock value.

        The calculation is blocked until stock semantics
        have been explicitly confirmed.

        Returns a proposal dictionary.
        """

        current_stock = cls._validate_quantity(
            current_stock,
            "Current stock",
        )

        delivered_quantity = cls._validate_quantity(
            delivered_quantity,
            "Delivered quantity",
        )

        stock_unit = UnitConverter.normalize_unit(
            stock_unit
        )

        delivered_unit = UnitConverter.normalize_unit(
            delivered_unit
        )

        try:
            converted_delivery = UnitConverter.convert(
                delivered_quantity,
                delivered_unit,
                stock_unit,
            )

        except UnitConversionError as error:
            raise StockCalculationError(
                str(error)
            ) from error

        if not stock_semantics_confirmed:

            return {
                "current_stock": current_stock,
                "delivered_quantity": delivered_quantity,
                "converted_delivery": converted_delivery,
                "stock_unit": stock_unit,
                "proposed_stock": None,
                "status": "PENDING_STOCK_SEMANTICS",
                "reason": (
                    "Confirm the meaning and measurement basis "
                    "of catalogue stock before applying an update."
                ),
            }

        proposed_stock = current_stock + converted_delivery

        return {
            "current_stock": current_stock,
            "delivered_quantity": delivered_quantity,
            "converted_delivery": converted_delivery,
            "stock_unit": stock_unit,
            "proposed_stock": proposed_stock,
            "status": "READY_FOR_REVIEW",
            "reason": (
                "Calculation completed. Manual approval is still "
                "required before updating the catalogue."
            ),
        }

    @classmethod
    def calculate_from_matching_record(
        cls,
        match_record,
        farmer_row,
        catalogue_row,
        stock_semantics_confirmed=False,
    ):
        """
        Calculate a proposal using one exact matching record.

        Requires:
            match_status
            delivered_quantity
            normalized_unit
            stock_quantity
        """

        if match_record.get("match_status") != "EXACT_MATCH":
            raise StockCalculationError(
                "Only EXACT_MATCH records can be processed."
            )

        delivered_quantity = farmer_row.get(
            "delivered_quantity"
        )

        delivered_unit = farmer_row.get(
            "normalized_unit"
        )

        current_stock = catalogue_row.get(
            "stock_quantity"
        )

        stock_unit = catalogue_row.get(
            "normalized_unit"
        )

        return cls.calculate_proposed_stock(
            current_stock=current_stock,
            delivered_quantity=delivered_quantity,
            stock_unit=stock_unit,
            delivered_unit=delivered_unit,
            stock_semantics_confirmed=stock_semantics_confirmed,
        )
