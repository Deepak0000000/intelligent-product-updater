
import pandas as pd

from rapidfuzz import process, fuzz

from src.preprocessing.data_cleaner import DataCleaner


def diagnose_parent_matches():

    cleaner = DataCleaner()

    catalogue_path = "input/product_catalogue.xlsx"
    farmer_path = "input/farmer_extract.xlsx"

    # Read Excel files.
    catalogue = pd.read_excel(catalogue_path)
    farmer = pd.read_excel(farmer_path)

    # Standardize farmer column names.
    farmer = farmer.rename(columns={
        "Product name": "product_name",
        "Unit": "unit"
    })

    # Clean both datasets.
    cleaned_catalogue = cleaner.clean_catalogue(catalogue)
    cleaned_farmer = cleaner.clean_farmer_extract(farmer)

    # Create a list of unique catalogue parent names.
    catalogue_names = (
        cleaned_catalogue["canonical_parent_name"]
        .dropna()
        .unique()
        .tolist()
    )

    print("\n" + "=" * 80)
    print("PARENT PRODUCT MATCHING DIAGNOSTICS")
    print("=" * 80)

    for _, farmer_row in cleaned_farmer.iterrows():

        farmer_name = farmer_row["canonical_farmer_name"]
        farmer_unit = farmer_row["normalized_unit"]

        print("\n" + "-" * 80)
        print("FARMER PRODUCT:", farmer_row["product_name"])
        print("CANONICAL NAME:", farmer_name)
        print("FARMER UNIT:", farmer_unit)

        # Check exact parent-name match.
        exact_records = cleaned_catalogue[
            cleaned_catalogue["canonical_parent_name"]
            == farmer_name
        ]

        if not exact_records.empty:

            print("\nEXACT PARENT NAME RECORDS:")

            print(
                exact_records[
                    [
                        "parent_product_name",
                        "child_product_name",
                        "canonical_parent_name",
                        "canonical_child_name",
                        "normalized_unit",
                        "item_code"
                    ]
                ].to_string(index=False)
            )

        else:
            print("\nNo exact parent-name match found.")

        # Diagnostic similarity search only.
        # These suggestions are NOT approved matches.
        suggestions = process.extract(
            farmer_name,
            catalogue_names,
            scorer=fuzz.WRatio,
            limit=5
        )

        print("\nTOP 5 SIMILAR PARENT NAMES:")

        for candidate_name, score, _ in suggestions:

            candidate_records = cleaned_catalogue[
                cleaned_catalogue["canonical_parent_name"]
                == candidate_name
            ]

            print(
                f"\nCandidate: {candidate_name}"
                f"\nSimilarity: {score}"
            )

            print(
                candidate_records[
                    [
                        "parent_product_name",
                        "child_product_name",
                        "normalized_unit",
                        "item_code"
                    ]
                ].head(5).to_string(index=False)
            )

    print("\n" + "=" * 80)
    print("PARENT DIAGNOSTICS COMPLETED")
    print("=" * 80)


if __name__ == "__main__":
    diagnose_parent_matches()
