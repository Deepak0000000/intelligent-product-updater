
"""
Real Excel Validation Integration Test

Runs schema and business validators against the actual
product catalogue and farmer extract.

Original Excel files are never modified.
"""

from src.ingestion.excel_reader import read_excel_file

from src.ingestion.column_mapper import (
    map_columns,
    standardize_dataframe,
)

from src.preprocessing.data_cleaner import DataCleaner

from src.validation import (
    SchemaValidator,
    BusinessValidator,
)


def print_report(title, report):

    print(f"\n{title}")
    print("=" * 60)

    print(f"Status: {report['status']}")
    print(f"Total issues: {report['total_issues']}")
    print(f"Errors: {report['error_count']}")
    print(f"Warnings: {report['warning_count']}")

    if not report["issues"].empty:
        print("\nISSUE DETAILS:")
        print(report["issues"].to_string(index=False))
    else:
        print("No validation issues found.")


def test_real_excel_validation():

    print("\nREAL EXCEL VALIDATION INTEGRATION")
    print("=" * 60)

    # ---------------------------------------------
    # 1. Load original Excel files
    # ---------------------------------------------

    catalogue_raw = read_excel_file(
        "input/product_catalogue.xlsx"
    )

    farmer_raw = read_excel_file(
        "input/farmer_extract.xlsx"
    )

    print(
        f"Catalogue rows loaded: {len(catalogue_raw)}"
    )

    print(
        f"Farmer rows loaded: {len(farmer_raw)}"
    )

    assert len(catalogue_raw) == 814
    assert len(farmer_raw) == 9

    # Preserve original data for safety verification.
    catalogue_original = catalogue_raw.copy(deep=True)
    farmer_original = farmer_raw.copy(deep=True)

    # ---------------------------------------------
    # 2. Map columns
    # ---------------------------------------------

    catalogue_mapping = map_columns(
        catalogue_raw,
        "catalogue",
    )

    farmer_mapping = map_columns(
        farmer_raw,
        "farmer",
    )

    assert catalogue_mapping["status"] == "SUCCESS"
    assert farmer_mapping["status"] == "SUCCESS"

    catalogue_mapped = standardize_dataframe(
        catalogue_raw,
        catalogue_mapping,
    )

    farmer_mapped = standardize_dataframe(
        farmer_raw,
        farmer_mapping,
    )

    print("\nColumn mapping completed successfully!")

    # ---------------------------------------------
    # 3. Clean data
    # ---------------------------------------------

    cleaner = DataCleaner()

    catalogue_clean = cleaner.clean_catalogue(
        catalogue_mapped
    )

    farmer_clean = cleaner.clean_farmer_extract(
        farmer_mapped
    )

    print("Data cleaning completed successfully!")

    # ---------------------------------------------
    # 4. Schema validation
    # ---------------------------------------------

    schema_validator = SchemaValidator()

    catalogue_schema = schema_validator.validate_catalogue(
        catalogue_clean
    )

    farmer_schema = schema_validator.validate_farmer_extract(
        farmer_clean
    )

    print_report(
        "CATALOGUE SCHEMA VALIDATION",
        catalogue_schema,
    )

    print_report(
        "FARMER SCHEMA VALIDATION",
        farmer_schema,
    )

    # ---------------------------------------------
    # 5. Business validation
    # ---------------------------------------------

    business_validator = BusinessValidator()

    catalogue_business = business_validator.validate_catalogue(
        catalogue_clean
    )

    farmer_business = business_validator.validate_farmer_extract(
        farmer_clean
    )

    print_report(
        "CATALOGUE BUSINESS VALIDATION",
        catalogue_business,
    )

    print_report(
        "FARMER BUSINESS VALIDATION",
        farmer_business,
    )

    # ---------------------------------------------
    # 6. Check duplicate item codes
    # ---------------------------------------------

    duplicate_issues = catalogue_business["issues"]

    duplicate_issues = duplicate_issues[
        duplicate_issues["code"] == "DUPLICATE_ITEM_CODE"
    ]

    print("\nDUPLICATE ITEM CODE SUMMARY")
    print("=" * 60)

    print(
        "Duplicate item-code warning records:",
        len(duplicate_issues),
    )

    if not duplicate_issues.empty:
        print(duplicate_issues.to_string(index=False))

    # ---------------------------------------------
    # 7. Final validation summary
    # ---------------------------------------------

    print("\nFINAL VALIDATION SUMMARY")
    print("=" * 60)

    reports = {
        "Catalogue schema": catalogue_schema,
        "Farmer schema": farmer_schema,
        "Catalogue business": catalogue_business,
        "Farmer business": farmer_business,
    }

    total_errors = 0
    total_warnings = 0

    for name, report in reports.items():

        total_errors += report["error_count"]
        total_warnings += report["warning_count"]

        print(
            f"{name}: {report['status']} "
            f"| Errors: {report['error_count']} "
            f"| Warnings: {report['warning_count']}"
        )

    print("-" * 60)
    print(f"Total errors: {total_errors}")
    print(f"Total warnings: {total_warnings}")

    # ---------------------------------------------
    # 8. Verify original data was not modified
    # ---------------------------------------------

    assert catalogue_raw.equals(catalogue_original)
    assert farmer_raw.equals(farmer_original)

    print("\nOriginal catalogue Excel: UNCHANGED")
    print("Original farmer Excel: UNCHANGED")

    print("\nReal Excel validation integration completed!")


if __name__ == "__main__":

    test_real_excel_validation()
