
import re
import unicodedata
import pandas as pd


def normalize_text(value):
    """
    Normalize product text while preserving Hindi characters,
    English letters, numbers and important product information.
    """

    # Handle missing values
    if pd.isna(value):
        return ""

    text = str(value)

    # Normalize Unicode characters
    text = unicodedata.normalize("NFC", text)

    # Convert to lowercase
    text = text.casefold()

    # Preserve Unicode letters (L), numbers (N),
    # combining marks (M), and whitespace.
    cleaned_characters = []

    for character in text:
        unicode_category = unicodedata.category(character)

        if (
            unicode_category[0] in ("L", "N", "M")
            or character.isspace()
        ):
            cleaned_characters.append(character)
        else:
            cleaned_characters.append(" ")

    text = "".join(cleaned_characters)

    # Remove extra spaces
    text = re.sub(r"\s+", " ", text).strip()

    return text


def normalize_product_name(product_name):
    return normalize_text(product_name)


def normalize_product_dataframe(
    dataframe,
    product_name_column="product_name"
):
    if product_name_column not in dataframe.columns:
        raise ValueError(
            f"Column '{product_name_column}' not found"
        )

    result = dataframe.copy()

    result["normalized_product_name"] = (
        result[product_name_column].apply(
            normalize_product_name
        )
    )

    return result
