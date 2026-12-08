
import pandas as pd

from src.preprocessing.data_cleaner import DataCleaner


def test_basic_cleaning():
    """Test basic product-name and unit cleaning."""

    cleaner = DataCleaner()

    dataframe = pd.DataFrame({
        "product_name": [
            "  Palak  ",
            "Yellow Capsicum",
            "Mint Leaves",
            None
        ],
        "unit": [
            "Bundle",
            "KG",
            "Bundles",
            None
        ]
    })

    result = cleaner.clean_dataframe(dataframe)

    assert result.loc[0, "normalized_product_name"] == "palak"
    assert result.loc[0, "canonical_product_name"] == "spinach"

    assert result.loc[1, "normalized_unit"] == "kg"
    assert result.loc[2, "normalized_unit"] == "bundle"

    assert result.loc[3, "matching_name_missing"]
    assert result.loc[3, "unit_missing"]
    assert result.loc[3, "requires_review"]

    print("Basic data cleaner tests passed!")


def test_catalogue_fallback():
    """Test parent fallback and parent-child identity separation."""

    cleaner = DataCleaner()

    dataframe = pd.DataFrame({
        "parent_product_name": [
            "Desi Cow Fresh A2 Milk",
            "Mustard Seed Natural",
            "Banana Flower"
        ],
        "child_product_name": [
            "आधा लीटर - Half Liter",
            "-",
            None
        ],
        "unit": [
            "ml",
            "kg",
            "piece"
        ]
    })

    result = cleaner.clean_catalogue(dataframe)

    # Check parent fallback for missing child names.
    assert result.loc[0, "used_parent_fallback"] == False
    assert result.loc[1, "used_parent_fallback"] == True
    assert result.loc[2, "used_parent_fallback"] == True

    # Check effective matching names.
    assert result.loc[0, "normalized_product_name"] == (
        "आधा लीटर half liter"
    )

    assert result.loc[1, "normalized_product_name"] == (
        "mustard seed natural"
    )

    assert result.loc[2, "normalized_product_name"] == (
        "banana flower"
    )

    # Verify parent identity and child variant are separate.
    assert result.loc[0, "canonical_parent_name"] == (
        "desi cow fresh a2 milk"
    )

    assert result.loc[0, "canonical_child_name"] == (
        "आधा लीटर half liter"
    )

    assert result.loc[1, "canonical_parent_name"] == (
        "mustard seed natural"
    )

    assert result.loc[1, "canonical_child_name"] == ""

    assert result.loc[2, "canonical_parent_name"] == (
        "banana flower"
    )

    assert result.loc[2, "canonical_child_name"] == ""

    print("Catalogue fallback tests passed!")
    print("Parent and child separation tests passed!")


def test_farmer_extract_cleaning():
    """Test farmer extract cleaning."""

    cleaner = DataCleaner()

    dataframe = pd.DataFrame({
        "product_name": [
            "Palak",
            "Yellow Capsicum",
            "Papaya"
        ],
        "unit": [
            "Bundle",
            "KG",
            "kg"
        ]
    })

    result = cleaner.clean_farmer_extract(dataframe)

    assert result.loc[0, "canonical_farmer_name"] == "spinach"
    assert result.loc[1, "canonical_farmer_name"] == "yellow capsicum"
    assert result.loc[2, "canonical_farmer_name"] == "papaya"

    assert result.loc[0, "normalized_unit"] == "bundle"
    assert result.loc[1, "normalized_unit"] == "kg"

    print("Farmer extract cleaning tests passed!")


def test_real_excel_files():
    """Test cleaning with actual project Excel files."""

    cleaner = DataCleaner()

    catalogue_path = "input/product_catalogue.xlsx"
    farmer_path = "input/farmer_extract.xlsx"

    # Read catalogue Excel file.
    catalogue = pd.read_excel(catalogue_path)

    # Read farmer extract Excel file.
    farmer = pd.read_excel(farmer_path)

    # Standardize farmer column names.
    farmer = farmer.rename(columns={
        "Product name": "product_name",
        "Unit": "unit"
    })

    # Verify required columns before cleaning.
    assert "parent_product_name" in catalogue.columns
    assert "child_product_name" in catalogue.columns
    assert "unit" in catalogue.columns

    assert "product_name" in farmer.columns
    assert "unit" in farmer.columns

    # Clean both datasets.
    cleaned_catalogue = cleaner.clean_catalogue(catalogue)
    cleaned_farmer = cleaner.clean_farmer_extract(farmer)

    # Verify catalogue output columns.
    assert "canonical_parent_name" in cleaned_catalogue.columns
    assert "canonical_child_name" in cleaned_catalogue.columns

    # Parent names should be available for all catalogue rows.
    assert cleaned_catalogue["canonical_parent_name"].ne("").all()

    # Verify farmer output columns.
    assert "canonical_farmer_name" in cleaned_farmer.columns

    # Display catalogue statistics.
    print("\n" + "=" * 60)
    print("CATALOGUE CLEANING RESULTS")
    print("=" * 60)

    print("Total catalogue rows:", len(cleaned_catalogue))

    print(
        "Missing parent names:",
        cleaned_catalogue["parent_name_missing"].sum()
    )

    print(
        "Missing child variants:",
        cleaned_catalogue["child_variant_missing"].sum()
    )

    print(
        "Rows requiring review:",
        cleaned_catalogue["requires_review"].sum()
    )

    # Display farmer statistics.
    print("\n" + "=" * 60)
    print("FARMER EXTRACT CLEANING RESULTS")
    print("=" * 60)

    print("Total farmer rows:", len(cleaned_farmer))

    print(
        "Missing farmer product names:",
        cleaned_farmer["matching_name_missing"].sum()
    )

    print(
        "Rows requiring review:",
        cleaned_farmer["requires_review"].sum()
    )

    # Display parent-child product records.
    print("\n" + "=" * 60)
    print("PARENT AND CHILD PRODUCT VALIDATION")
    print("=" * 60)

    print(
        cleaned_catalogue[
            [
                "parent_product_name",
                "child_product_name",
                "canonical_parent_name",
                "canonical_child_name",
                "normalized_unit"
            ]
        ].head(15).to_string(index=False)
    )

    # Display farmer product records.
    print("\n" + "=" * 60)
    print("FARMER PRODUCT VALIDATION")
    print("=" * 60)

    print(
        cleaned_farmer[
            [
                "product_name",
                "canonical_farmer_name",
                "normalized_unit"
            ]
        ].to_string(index=False)
    )

    print("\nReal Excel cleaning test passed!")


if __name__ == "__main__":

    test_basic_cleaning()

    test_catalogue_fallback()

    test_farmer_extract_cleaning()

    test_real_excel_files()
