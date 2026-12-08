
from src.ingestion.excel_reader import read_excel_file

from src.ingestion.column_mapper import (
    map_columns,
    standardize_dataframe,
)

from src.preprocessing.data_cleaner import DataCleaner


def inspect_validation_issues():

    print("\nCATALOGUE ISSUE INVESTIGATION")
    print("=" * 70)

    # Load catalogue
    catalogue_raw = read_excel_file(
        "input/product_catalogue.xlsx"
    )

    mapping = map_columns(
        catalogue_raw,
        "catalogue",
    )

    assert mapping["status"] == "SUCCESS"

    catalogue_mapped = standardize_dataframe(
        catalogue_raw,
        mapping,
    )

    cleaner = DataCleaner()

    catalogue_clean = cleaner.clean_catalogue(
        catalogue_mapped
    )

    # Columns useful for investigation
    desired_columns = [
        "product_id",
        "parent_product_name",
        "child_product_name",
        "canonical_parent_name",
        "canonical_child_name",
        "item_code",
        "sale_price",
        "mrp",
        "stock_quantity",
        "quantity",
        "unit",
        "product_type",
        "category",
        "brand",
    ]

    available_columns = [
        column
        for column in desired_columns
        if column in catalogue_clean.columns
    ]

    # ---------------------------------------------
    # 1. Investigate sale price errors
    # ---------------------------------------------

    print("\nSALE PRICE ABOVE MRP")
    print("=" * 70)

    price_error_indices = [518, 774]

    for index in price_error_indices:

        if index not in catalogue_clean.index:
            print(f"Index {index} not found!")
            continue

        row = catalogue_clean.loc[index]

        print(f"\nDataFrame index: {index}")
        print(f"Excel row: {index + 2}")

        print(
            row[available_columns].to_string()
        )

    # ---------------------------------------------
    # 2. Investigate duplicate item codes
    # ---------------------------------------------

    print("\nDUPLICATE ITEM CODES")
    print("=" * 70)

    duplicate_indices = [614, 615]

    for index in duplicate_indices:

        if index not in catalogue_clean.index:
            print(f"Index {index} not found!")
            continue

        row = catalogue_clean.loc[index]

        print(f"\nDataFrame index: {index}")
        print(f"Excel row: {index + 2}")

        print(
            row[available_columns].to_string()
        )

    # ---------------------------------------------
    # 3. Show all records with duplicate codes
    # ---------------------------------------------

    print("\nALL DUPLICATE ITEM CODE RECORDS")
    print("=" * 70)

    duplicate_codes = (
        catalogue_clean["item_code"]
        .dropna()
        .astype(str)
    )

    duplicate_codes = duplicate_codes[
        duplicate_codes.str.strip() != ""
    ]

    duplicate_codes = duplicate_codes[
        duplicate_codes.duplicated(keep=False)
    ].unique()

    for code in duplicate_codes:

        matching_rows = catalogue_clean[
            catalogue_clean["item_code"].astype(str) == code
        ]

        print(f"\nItem code: {code}")

        print(
            matching_rows[available_columns].to_string()
        )

    print("\nInvestigation completed.")
    print("No catalogue values were modified.")


if __name__ == "__main__":

    inspect_validation_issues()
