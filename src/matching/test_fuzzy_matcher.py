
import pandas as pd

from src.matching.fuzzy_matcher import FuzzyMatcher


def create_test_data():
    """Create sample farmer and catalogue data."""

    farmer_df = pd.DataFrame([
        {
            "canonical_farmer_name": "spinach",
            "normalized_unit": "bundle",
        },
        {
            "canonical_farmer_name": "yellow capsicum",
            "normalized_unit": "kg",
        },
        {
            "canonical_farmer_name": "fresh lettuce",
            "normalized_unit": "bundle",
        },
    ])

    catalogue_df = pd.DataFrame([
        {
            "canonical_parent_name": "spinach",
            "canonical_child_name": "",
            "normalized_unit": "bundle",
            "item_code": "1001",
        },
        {
            "canonical_parent_name": "yellow capsicum natural",
            "canonical_child_name": "250 gm",
            "normalized_unit": "g",
            "item_code": "1002",
        },
        {
            "canonical_parent_name": "green lettuce",
            "canonical_child_name": "",
            "normalized_unit": "bundle",
            "item_code": "1003",
        },
        {
            "canonical_parent_name": "green lettuce",
            "canonical_child_name": "large",
            "normalized_unit": "bundle",
            "item_code": "1004",
        },
    ])

    return farmer_df, catalogue_df


def test_fuzzy_candidates():
    """Test fuzzy candidate generation."""

    farmer_df, catalogue_df = create_test_data()

    matcher = FuzzyMatcher(min_score=60)

    results = matcher.find_candidates(
        farmer_df,
        catalogue_df
    )

    assert not results.empty
    assert "similarity_score" in results.columns
    assert "candidate_parent_name" in results.columns

    print("Fuzzy candidate generation test passed!")


def test_similarity_score():
    """Test similarity score boundaries."""

    farmer_df, catalogue_df = create_test_data()

    matcher = FuzzyMatcher(min_score=60)

    results = matcher.find_candidates(
        farmer_df,
        catalogue_df
    )

    assert results["similarity_score"].between(60, 100).all()

    print("Similarity score test passed!")


def test_unit_mismatch():
    """Test that different units are detected."""

    farmer_df, catalogue_df = create_test_data()

    matcher = FuzzyMatcher(min_score=60)

    results = matcher.find_candidates(
        farmer_df,
        catalogue_df
    )

    yellow_capsicum = results[
        results["farmer_product_name"] == "yellow capsicum"
    ]

    assert not yellow_capsicum.empty
    assert not yellow_capsicum["unit_match"].any()

    print("Unit mismatch test passed!")


def test_manual_review_required():
    """Verify that fuzzy candidates are never automatically approved."""

    farmer_df, catalogue_df = create_test_data()

    matcher = FuzzyMatcher(min_score=60)

    results = matcher.find_candidates(
        farmer_df,
        catalogue_df
    )

    assert (
        results["review_status"] == "REVIEW_REQUIRED"
    ).all()

    print("Manual review safety test passed!")


def test_multiple_variants():
    """Test multiple catalogue variants for the same parent."""

    farmer_df, catalogue_df = create_test_data()

    matcher = FuzzyMatcher(min_score=60)

    results = matcher.find_candidates(
        farmer_df,
        catalogue_df
    )

    lettuce_results = results[
        results["candidate_parent_name"] == "green lettuce"
    ]

    assert len(lettuce_results) == 2

    print("Multiple catalogue variants test passed!")


def test_summary():
    """Test fuzzy matching summary."""

    farmer_df, catalogue_df = create_test_data()

    matcher = FuzzyMatcher(min_score=60)

    results = matcher.find_candidates(
        farmer_df,
        catalogue_df
    )

    summary = matcher.get_summary(results)

    assert summary["total_candidates"] == len(results)
    assert summary["review_required"] == len(results)

    print("Fuzzy matching summary test passed!")

    print("\nTEST SUMMARY")
    print("=" * 45)

    for key, value in summary.items():
        print(f"{key}: {value}")


def test_missing_required_columns():
    """Test missing required column validation."""

    farmer_df = pd.DataFrame([
        {
            "product_name": "spinach"
        }
    ])

    catalogue_df = pd.DataFrame([
        {
            "canonical_parent_name": "spinach",
            "canonical_child_name": "",
            "normalized_unit": "bundle",
        }
    ])

    matcher = FuzzyMatcher()

    try:
        matcher.find_candidates(
            farmer_df,
            catalogue_df
        )

        assert False, "Expected ValueError was not raised."

    except ValueError as error:
        assert "canonical_farmer_name" in str(error)

    print("Missing required columns test passed!")


def test_empty_dataframe():
    """Test behavior when farmer or catalogue data is empty."""

    farmer_df, catalogue_df = create_test_data()

    matcher = FuzzyMatcher()

    empty_farmer = farmer_df.iloc[0:0]

    results = matcher.find_candidates(
        empty_farmer,
        catalogue_df
    )

    assert results.empty
    assert list(results.columns) == matcher.OUTPUT_COLUMNS

    print("Empty dataframe test passed!")



def test_invalid_configuration():
    """Test that invalid matcher configurations are rejected."""

    invalid_configurations = [
        {
            "min_score": 110
        },
        {
            "min_score": 70,
            "medium_confidence_score": 90,
            "high_confidence_score": 80
        },
        {
            "max_candidates": 0
        },
        {
            "high_confidence_score": 101
        },
        {
            "medium_confidence_score": -1
        }
    ]

    for configuration in invalid_configurations:

        try:
            FuzzyMatcher(**configuration)

        except ValueError:
            continue

        raise AssertionError(
            f"Invalid configuration was accepted: {configuration}"
        )

    print("Invalid configuration test passed!")



def test_real_excel_files():
    """
    Test exact and fuzzy matching using actual project Excel files.

    Exact matching runs first.
    Only unmatched farmer products go to fuzzy matching.
    """

    from src.preprocessing.data_cleaner import DataCleaner
    from src.matching.exact_matcher import ExactMatcher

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

    # -------------------------------------------------
    # STAGE 1: EXACT MATCHING
    # -------------------------------------------------

    exact_matcher = ExactMatcher()

    exact_results = exact_matcher.match_products(
        cleaned_farmer,
        cleaned_catalogue
    )

    exact_summary = exact_matcher.get_summary(exact_results)

    print("\n" + "=" * 65)
    print("EXACT MATCHING SUMMARY")
    print("=" * 65)

    for key, value in exact_summary.items():
        print(f"{key}: {value}")

    # Identify only UNMATCHED farmer products.
    unmatched_positions = [
        index
        for index, result in enumerate(exact_results)
        if result["match_status"] == ExactMatcher.UNMATCHED
    ]

    fuzzy_input = cleaned_farmer.iloc[
        unmatched_positions
    ].copy()

    print("\nProducts sent to fuzzy matching:", len(fuzzy_input))

    # -------------------------------------------------
    # STAGE 2: FUZZY MATCHING
    # -------------------------------------------------

    fuzzy_matcher = FuzzyMatcher(
        min_score=70,
        high_confidence_score=85,
        medium_confidence_score=75,
        max_candidates=5
    )

    fuzzy_results = fuzzy_matcher.find_candidates(
        fuzzy_input,
        cleaned_catalogue
    )

    fuzzy_summary = fuzzy_matcher.get_summary(
        fuzzy_results
    )

    print("\n" + "=" * 65)
    print("FUZZY MATCHING SUMMARY")
    print("=" * 65)

    for key, value in fuzzy_summary.items():
        print(f"{key}: {value}")

    # -------------------------------------------------
    # STAGE 3: DISPLAY CANDIDATES
    # -------------------------------------------------

    print("\n" + "=" * 65)
    print("FUZZY CANDIDATE DETAILS")
    print("=" * 65)

    if fuzzy_results.empty:

        print("No fuzzy candidates found above minimum score.")

    else:

        display_columns = [
            "farmer_product_name",
            "farmer_unit",
            "candidate_parent_name",
            "candidate_child_name",
            "candidate_unit",
            "item_code",
            "similarity_score",
            "unit_match",
            "candidate_type",
            "review_status"
        ]

        print(
            fuzzy_results[display_columns].to_string(
                index=False
            )
        )

    # -------------------------------------------------
    # STAGE 4: SAFETY VALIDATION
    # -------------------------------------------------

    assert len(exact_results) == len(cleaned_farmer)

    assert len(fuzzy_input) == len(unmatched_positions)

    if not fuzzy_results.empty:

        assert (
            fuzzy_results["review_status"] == "REVIEW_REQUIRED"
        ).all()

        assert (
            fuzzy_results["similarity_score"].between(70, 100)
        ).all()

    # Every fuzzy candidate must come from an unmatched farmer product.
    unmatched_names = set(
        fuzzy_input["canonical_farmer_name"].dropna()
    )

    fuzzy_names = set(
        fuzzy_results["farmer_product_name"].dropna()
    )

    assert fuzzy_names.issubset(unmatched_names)

    print("\nReal Excel fuzzy matching integration test passed!")


if __name__ == "__main__":

    test_fuzzy_candidates()

    test_similarity_score()

    test_unit_mismatch()

    test_manual_review_required()

    test_multiple_variants()

    test_summary()

    test_missing_required_columns()

    test_empty_dataframe()

    test_invalid_configuration()

    test_real_excel_files()

    print("\nAll fuzzy matcher tests passed successfully!")
