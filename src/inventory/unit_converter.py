
"""
Unit Converter Module

Converts quantities between compatible measurement units.

Supported conversions:
    kg <-> g
    l  <-> ml

Incompatible units such as piece, bundle, kg and l
cannot be converted into one another.
"""

import math


class UnitConversionError(Exception):
    """Raised when a unit conversion is invalid or unsupported."""
    pass


class UnitConverter:
    """Safely converts quantities between compatible units."""

    # Conversion factors relative to the base unit.
    # Base units: g for weight and ml for volume.

    UNIT_ALIASES = {
        "kg": "kg",
        "kgs": "kg",
        "kilogram": "kg",
        "kilograms": "kg",

        "g": "g",
        "gm": "g",
        "gms": "g",
        "gram": "g",
        "grams": "g",

        "l": "l",
        "ltr": "l",
        "litre": "l",
        "litres": "l",
        "liter": "l",
        "liters": "l",

        "ml": "ml",
        "millilitre": "ml",
        "millilitres": "ml",
        "milliliter": "ml",
        "milliliters": "ml",

        "piece": "piece",
        "pc": "piece",
        "pcs": "piece",
        "pieces": "piece",

        "bundle": "bundle",
        "bundles": "bundle",
    }

    CONVERSION_FACTORS = {
        "kg": {"g": 1000.0},
        "g": {"kg": 0.001},
        "l": {"ml": 1000.0},
        "ml": {"l": 0.001},
    }

    UNIT_CATEGORIES = {
        "kg": "weight",
        "g": "weight",
        "l": "volume",
        "ml": "volume",
        "piece": "count",
        "bundle": "bundle",
    }

    @classmethod
    def normalize_unit(cls, unit):
        """
        Normalize a unit name.

        Examples:
            kilograms -> kg
            gm -> g
            litre -> l
            pcs -> piece
        """

        if unit is None:
            raise UnitConversionError("Unit cannot be empty.")

        normalized = str(unit).strip().casefold()

        if not normalized:
            raise UnitConversionError("Unit cannot be empty.")

        if normalized not in cls.UNIT_ALIASES:
            raise UnitConversionError(
                f"Unsupported unit: {unit}"
            )

        return cls.UNIT_ALIASES[normalized]

    @classmethod
    def are_compatible(cls, from_unit, to_unit):
        """Check whether two units belong to the same category."""

        source = cls.normalize_unit(from_unit)
        target = cls.normalize_unit(to_unit)

        return (
            cls.UNIT_CATEGORIES[source]
            == cls.UNIT_CATEGORIES[target]
        )

    @classmethod
    def convert(cls, quantity, from_unit, to_unit):
        """
        Convert a quantity between compatible units.

        Examples:
            convert(2, "kg", "g")  -> 2000
            convert(500, "g", "kg") -> 0.5
            convert(2, "l", "ml")  -> 2000
        """

        try:
            quantity = float(quantity)
        except (TypeError, ValueError):
            raise UnitConversionError(
                "Quantity must be a valid number."
            )

        if not math.isfinite(quantity):
            raise UnitConversionError(
                "Quantity must be a finite number."
            )

        if quantity < 0:
            raise UnitConversionError(
                "Quantity cannot be negative."
            )

        source = cls.normalize_unit(from_unit)
        target = cls.normalize_unit(to_unit)

        # Same unit: no conversion required.
        if source == target:
            return quantity

        # Reject incompatible categories.
        if not cls.are_compatible(source, target):
            raise UnitConversionError(
                f"Cannot convert '{source}' to '{target}'. "
                "The units are incompatible."
            )

        conversion_factor = cls.CONVERSION_FACTORS.get(
            source, {}
        ).get(target)

        if conversion_factor is None:
            raise UnitConversionError(
                f"Conversion from '{source}' to '{target}' "
                "is not supported."
            )

        return quantity * conversion_factor

    @classmethod
    def get_conversion_factor(cls, from_unit, to_unit):
        """Return the conversion multiplier for compatible units."""

        source = cls.normalize_unit(from_unit)
        target = cls.normalize_unit(to_unit)

        if source == target:
            return 1.0

        if not cls.are_compatible(source, target):
            raise UnitConversionError(
                f"Cannot convert '{source}' to '{target}'."
            )

        factor = cls.CONVERSION_FACTORS.get(
            source, {}
        ).get(target)

        if factor is None:
            raise UnitConversionError(
                f"Conversion from '{source}' to '{target}' "
                "is not supported."
            )

        return factor
