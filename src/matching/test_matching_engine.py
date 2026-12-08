
from src.ingestion.excel_reader import read_excel_file
from src.ingestion.column_mapper import (
    map_columns,
    standardize_dataframe,
)
from src.preprocessing.data_cleaner import DataCleaner
from src.matching.matching_engine import MatchingEngine


def test_matching_engine_with_real_excel():

    print("\nTesting Matching Engine with real Excel files...")
    print("=" * 60)

    # ---------------------------------------------
    # 1. Read Excel files
    # ---------------------------------------------

    catalogue_path = "input/product_catalogue.xlsx"
    farmer_path = "input/farmer_extract.xlsx"

    catalogue_raw = read_excel_file(catalogue_path)
    farmer_raw = read_excel_file(farmer_path)

    print("Excel files loaded successfully.")

    # ---------------------------------------------
    # 2. Map original Excel columns
    # ---------------------------------------------

    catalogue_mapping = map_columns(
        catalogue_raw,
        "catalogue",
    )

    farmer_mapping = map_columns(
        farmer_raw,
        "farmer",
    )

    print("\nCOLUMN MAPPING SUMMARY")
    print("-" * 60)

    print("Catalogue mapping:", catalogue_mapping["status"])
    print("Farmer mapping:", farmer_mapping["status"])

    if catalogue_mapping["status"] != "SUCCESS":
        raise ValueError(
            f"Catalogue mapping failed: {catalogue_mapping}"
        )

    if farmer_mapping["status"] != "SUCCESS":
        raise ValueError(
            f"Farmer mapping failed: {farmer_mapping}"
        )

    # ---------------------------------------------
    # 3. Standardize DataFrames
    # ---------------------------------------------

    catalogue_mapped = standardize_dataframe(
        catalogue_raw,
        catalogue_mapping,
    )

    farmer_mapped = standardize_dataframe(
        farmer_raw,
        farmer_mapping,
    )

    print("\nColumn standardization completed.")

    # ---------------------------------------------
    # 4. Clean data
    # ---------------------------------------------

    cleaner = DataCleaner()

    catalogue_clean = cleaner.clean_catalogue(
        catalogue_mapped
    )

    farmer_clean = cleaner.clean_farmer_extract(
        farmer_mapped
    )

    print("Data cleaning completed.")

    # ---------------------------------------------
    # 5. Run Matching Engine
    # ---------------------------------------------

    engine = MatchingEngine()

    results = engine.run(
        farmer_clean,
        catalogue_clean,
    )

    # ---------------------------------------------
    # 6. Display exact matching results
    # ---------------------------------------------

    print("\nEXACT MATCHING RESULTS")
    print("=" * 60)

    if results["exact_results"].empty:
        print("No exact matching results.")
    else:
        print(results["exact_results"].to_string(index=False))

    # ---------------------------------------------
    # 7. Display fuzzy matching results
    # ---------------------------------------------

    print("\nFUZZY MATCHING RESULTS")
    print("=" * 60)

    if results["fuzzy_results"].empty:
        print("No fuzzy candidates found.")
    else:
        print(results["fuzzy_results"].to_string(index=False))

    # ---------------------------------------------
    # 8. Display matching summary
    # ---------------------------------------------

    print("\nMATCHING ENGINE SUMMARY")
    print("=" * 60)

    for key, value in results["summary"].items():
        print(f"{key}: {value}")

    # ---------------------------------------------
    # 9. Validate results
    # ---------------------------------------------

    assert len(results["exact_results"]) == len(farmer_clean), (
        "Exact results count does not match farmer product count."
    )

    assert len(results["fuzzy_input"]) == results["summary"][
        "unmatched_products"
    ], "Fuzzy input should contain only unmatched products."

    assert set(
        results["fuzzy_input"]["canonical_farmer_name"]
    ).issubset(
        set(farmer_clean["canonical_farmer_name"])
    ), "Fuzzy input contains unknown farmer products."

    if not results["fuzzy_results"].empty:

        assert (
            results["fuzzy_results"]["review_status"]
            .eq("REVIEW_REQUIRED")
            .all()
        ), "Fuzzy candidates must require manual review."

    print("\nAll Matching Engine validation checks passed!")
    print("Real Excel matching engine test completed successfully.")


if __name__ == "__main__":
    test_matching_engine_with_real_excel()
