
"""
Pack Calculator Module

Calculates total product quantity from pack size
and number of packs.

This module does not modify inventory stock.
"""

import math

from src.inventory.unit_converter import (
    UnitConverter,
    UnitConversionError,
)


class PackCalculationError(Exception):
    """Raised when pack calculation is invalid."""
    pass


class PackCalculator:
    """Calculates total quantity from pack information."""

    @staticmethod
    def _validate_positive_number(value, field_name):
        """Validate that a value is a finite positive number."""

        try:
            number = float(value)
        except (TypeError, ValueError):
            raise PackCalculationError(
                f"{field_name} must be a valid number."
            )

        if not math.isfinite(number) or number <= 0:
            raise PackCalculationError(
                f"{field_name} must be greater than zero."
            )

        return number

    @classmethod
    def calculate_total_quantity(
        cls,
        pack_size,
        pack_unit,
        count_of_pack,
        output_unit=None,
    ):
        """
        Calculate total quantity from pack size and pack count.

        Example:
            pack_size=500
            pack_unit="g"
            count_of_pack=4
            output_unit="kg"

            Result: 2.0
        """

        pack_size = cls._validate_positive_number(
            pack_size,
            "Pack size",
        )

        count_of_pack = cls._validate_positive_number(
            count_of_pack,
            "Count of packs",
        )

        try:
            normalized_pack_unit = (
                UnitConverter.normalize_unit(pack_unit)
            )

            total_quantity = pack_size * count_of_pack

            if output_unit is not None:

                total_quantity = UnitConverter.convert(
                    total_quantity,
                    normalized_pack_unit,
                    output_unit,
                )

                result_unit = UnitConverter.normalize_unit(
                    output_unit
                )

            else:
                result_unit = normalized_pack_unit

            return {
                "pack_size": pack_size,
                "pack_unit": normalized_pack_unit,
                "count_of_pack": count_of_pack,
                "total_quantity": total_quantity,
                "unit": result_unit,
                "calculation_status": "SUCCESS",
            }

        except UnitConversionError as error:
            raise PackCalculationError(str(error)) from error

    @classmethod
    def calculate_from_farmer_row(
        cls,
        farmer_row,
        output_unit=None,
    ):
        """
        Calculate pack quantity from a farmer DataFrame row.

        Required fields:
            pack_size
            count_of_pack
            unit

        This function does not use delivered_quantity
        or ordered_quantity as substitutes.
        """

        required_fields = [
            "pack_size",
            "count_of_pack",
            "normalized_unit",
        ]

        missing_fields = [
            field
            for field in required_fields
            if field not in farmer_row.index
        ]

        if missing_fields:
            raise PackCalculationError(
                f"Missing farmer fields: {missing_fields}"
            )

        return cls.calculate_total_quantity(
            pack_size=farmer_row["pack_size"],
            pack_unit=farmer_row["normalized_unit"],
            count_of_pack=farmer_row["count_of_pack"],
            output_unit=output_unit,
        )
