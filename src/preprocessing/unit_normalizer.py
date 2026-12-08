
import re
import pandas as pd


# Standard unit aliases
UNIT_ALIASES = {
    # Weight
    "kg": "kg",
    "kgs": "kg",
    "k.g": "kg",
    "kilogram": "kg",
    "kilograms": "kg",

    "g": "g",
    "gm": "g",
    "gms": "g",
    "gram": "g",
    "grams": "g",

    # Volume
    "l": "l",
    "ltr": "l",
    "litre": "l",
    "litres": "l",
    "liter": "l",
    "liters": "l",

    "ml": "ml",
    "milliliter": "ml",
    "milliliters": "ml",
    "millilitre": "ml",
    "millilitres": "ml",

    # Count
    "pc": "piece",
    "pcs": "piece",
    "piece": "piece",
    "pieces": "piece",

    # Bundle
    "bundles": "bundle",
    "bundle": "bundle",
}


def normalize_unit(unit):
    """
    Convert different spellings of a unit
    into one standard unit.
    """

    if pd.isna(unit):
        return ""

    # Convert to lowercase and remove spaces
    unit = str(unit).casefold().strip()

    # Remove unnecessary punctuation
    unit = re.sub(r"[^\w]", "", unit)

    # Return standardized unit
    return UNIT_ALIASES.get(unit, unit)


def normalize_unit_dataframe(
    dataframe,
    unit_column="unit"
):
    """
    Add a normalized_unit column.
    Original unit values remain unchanged.
    """

    if unit_column not in dataframe.columns:
        raise ValueError(
            f"Column '{unit_column}' not found"
        )

    result = dataframe.copy()

    result["normalized_unit"] = (
        result[unit_column].apply(normalize_unit)
    )

    return result
