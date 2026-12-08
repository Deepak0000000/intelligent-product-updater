
import pandas as pd

from src.matching.exact_matcher import ExactMatcher


def create_catalogue():
    """Create sample catalogue data for testing."""

    return pd.DataFrame({
        "product_id": [101, 102, 103, 104, 105, 106],
        "parent_product_name": [
            "Papaya",
            "Water Apple",
            "Spinach",
            "Spinach",
            "Raw Banana",
            "Yellow Capsicum"
        ],
        "child_product_name": [
            "-",
            "Red",
            "-",
            "-",
            "10 pcs",
            "-"
        ],
        "canonical_parent_name": [
            "papaya",
            "water apple",
            "spinach",
            "spinach",
            "raw banana",
            "yellow capsicum"
        ],
        "canonical_child_name": [
            "",
            "red",
            "",
            "",
            "10 pcs",
            ""
        ],
        "normalized_unit": [
            "kg",
            "piece",
            "bundle",
            "bundle",
            "piece",
            "kg"
        ],
        "item_code": [
            "ITEM001",
            "ITEM002",
            "ITEM003",
            "ITEM004",
            "ITEM005",
            "ITEM006"
        ]
    })


def create_farmer_extract():
    """Create sample farmer extract data for testing."""

    return pd.DataFrame({
        "product_name": [
            "Papaya",
            "Water Apple",
            "Spinach",
            "Raw Banana",
            "Yellow Capsicum",
            "Beetroot Ooty",
            None
        ],
        "canonical_farmer_name": [
            "papaya",
            "water apple",
            "spinach",
            "raw banana",
            "yellow capsicum",
            "beetroot ooty",
            ""
        ],
        "normalized_unit": [
            "kg",
            "piece",
            "bundle",
            "piece",
            "bundle",
            "kg",
            "kg"
        ]
    })


def test_exact_match():
    """Test a safe exact parent-level match."""

    matcher = ExactMatcher()

    farmer = pd.DataFrame({
        "canonical_farmer_name": ["papaya"],
        "normalized_unit": ["kg"]
    })

    catalogue = create_catalogue()

    results = matcher.match_products(
        farmer,
        catalogue
    )

    assert len(results) == 1

    result = results[0]

    assert result["match_status"] == ExactMatcher.EXACT_MATCH
    assert result["matched_item_code"] == "ITEM001"
    assert result["matched_product_id"] == "101"
    assert result["unit_match"] is True

    print("Exact match test passed!")


def test_ambiguous_match():
    """Test multiple catalogue records with the same parent and unit."""

    matcher = ExactMatcher()

    farmer = pd.DataFrame({
        "canonical_farmer_name": ["spinach"],
        "normalized_unit": ["bundle"]
    })

    catalogue = create_catalogue()

    results = matcher.match_products(
        farmer,
        catalogue
    )

    result = results[0]

    assert result["match_status"] == ExactMatcher.AMBIGUOUS
    assert result["candidate_count"] == 2
    assert result["matched_item_code"] is None

    print("Ambiguous match test passed!")


def test_variant_review():
    """Test that child variants are not automatically selected."""

    matcher = ExactMatcher()

    farmer = pd.DataFrame({
        "canonical_farmer_name": ["water apple"],
        "normalized_unit": ["piece"]
    })

    catalogue = create_catalogue()

    results = matcher.match_products(
        farmer,
        catalogue
    )

    result = results[0]

    assert result["match_status"] == ExactMatcher.VARIANT_REVIEW
    assert result["matched_item_code"] is None
    assert result["candidate_count"] == 1

    print("Variant review test passed!")


def test_unit_mismatch():
    """Test exact product name with a different unit."""

    matcher = ExactMatcher()

    farmer = pd.DataFrame({
        "canonical_farmer_name": ["yellow capsicum"],
        "normalized_unit": ["bundle"]
    })

    catalogue = create_catalogue()

    results = matcher.match_products(
        farmer,
        catalogue
    )

    result = results[0]

    assert result["match_status"] == ExactMatcher.UNIT_MISMATCH
    assert result["candidate_count"] == 1
    assert result["matched_item_code"] is None

    print("Unit mismatch test passed!")


def test_unmatched_product():
    """Test a product that does not exist in the catalogue."""

    matcher = ExactMatcher()

    farmer = pd.DataFrame({
        "canonical_farmer_name": ["beetroot ooty"],
        "normalized_unit": ["kg"]
    })

    catalogue = create_catalogue()

    results = matcher.match_products(
        farmer,
        catalogue
    )

    result = results[0]

    assert result["match_status"] == ExactMatcher.UNMATCHED
    assert result["candidate_count"] == 0
    assert result["matched_item_code"] is None

    print("Unmatched product test passed!")


def test_invalid_input():
    """Test missing product name."""

    matcher = ExactMatcher()

    farmer = pd.DataFrame({
        "canonical_farmer_name": [""],
        "normalized_unit": ["kg"]
    })

    catalogue = create_catalogue()

    results = matcher.match_products(
        farmer,
        catalogue
    )

    result = results[0]

    assert result["match_status"] == ExactMatcher.INVALID_INPUT

    print("Invalid input test passed!")


def test_summary():
    """Test matching summary statistics."""

    matcher = ExactMatcher()

    farmer = create_farmer_extract()
    catalogue = create_catalogue()

    results = matcher.match_products(
        farmer,
        catalogue
    )

    summary = matcher.get_summary()

    assert summary["total_farmer_products"] == 7
    assert summary["exact_matches"] == 1
    assert summary["ambiguous_matches"] == 1
    assert summary["variant_reviews"] == 2
    assert summary["unit_mismatches"] == 1
    assert summary["unmatched_products"] == 1
    assert summary["invalid_inputs"] == 1

    print("Matching summary test passed!")
    print("\nTEST SUMMARY")
    print("=" * 45)

    for key, value in summary.items():
        print(f"{key}: {value}")


def test_missing_required_columns():
    """Test validation of required input columns."""

    matcher = ExactMatcher()

    farmer = pd.DataFrame({
        "canonical_farmer_name": ["papaya"]
    })

    catalogue = create_catalogue()

    try:
        matcher.match_products(
            farmer,
            catalogue
        )

        assert False, "Expected ValueError was not raised."

    except ValueError as error:
        assert "normalized_unit" in str(error)

    print("Missing required columns test passed!")


def test_real_excel_files():
    """Test matching using the actual project Excel files."""

    from src.preprocessing.data_cleaner import DataCleaner

    cleaner = DataCleaner()

    catalogue_path = "input/product_catalogue.xlsx"
    farmer_path = "input/farmer_extract.xlsx"

    # Read original Excel files.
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

    # Run exact matching.
    matcher = ExactMatcher()

    results = matcher.match_products(
        cleaned_farmer,
        cleaned_catalogue
    )

    summary = matcher.get_summary(results)

    print("\n" + "=" * 60)
    print("REAL EXCEL EXACT MATCHING RESULTS")
    print("=" * 60)

    for key, value in summary.items():
        print(f"{key}: {value}")

    print("\nDETAILED MATCHING RESULTS")
    print("=" * 60)

    result_df = pd.DataFrame(results)

    display_columns = [
        "farmer_product_name",
        "farmer_unit",
        "match_status",
        "match_reason",
        "candidate_count",
        "matched_item_code"
    ]

    print(
        result_df[display_columns].to_string(index=False)
    )

    # Verify that every farmer row has one result.
    assert len(results) == len(cleaned_farmer)

    # Verify that all results have a valid status.
    valid_statuses = {
        ExactMatcher.EXACT_MATCH,
        ExactMatcher.AMBIGUOUS,
        ExactMatcher.VARIANT_REVIEW,
        ExactMatcher.UNIT_MISMATCH,
        ExactMatcher.UNMATCHED,
        ExactMatcher.INVALID_INPUT
    }

    assert all(
        result["match_status"] in valid_statuses
        for result in results
    )

    print("\nReal Excel exact matching test passed!")


if __name__ == "__main__":

    test_exact_match()

    test_ambiguous_match()

    test_variant_review()

    test_unit_mismatch()

    test_unmatched_product()

    test_invalid_input()

    test_summary()

    test_missing_required_columns()

    test_real_excel_files()
