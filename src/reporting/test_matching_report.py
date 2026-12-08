
"""
Tests for MatchingReport.

Coverage:
    1. Unmatched product explanations
    2. Fuzzy candidate identification
    3. Input DataFrame preservation
    4. Original column preservation
    5. Variant review explanations
    6. Unit mismatch explanations
    7. Ambiguous match explanations
    8. Invalid input explanations
    9. Review priority assignment
    10. Manual review safety
"""

import pandas as pd

from src.reporting.matching_report import MatchingReport


# --------------------------------------------------
# Shared test data
# --------------------------------------------------

def _create_unmatched_test_data():

    exact_results = pd.DataFrame([
        {
            "farmer_index": 0,
            "farmer_product_name": "Unknown Vegetable",
            "farmer_unit": "kg",
            "match_status": "UNMATCHED",
            "match_reason": "No exact match found.",
            "matched_catalogue_index": None,
        },
        {
            "farmer_index": 1,
            "farmer_product_name": "Fresh Tomato",
            "farmer_unit": "kg",
            "match_status": "UNMATCHED",
            "match_reason": "No exact match found.",
            "matched_catalogue_index": None,
        },
    ])

    fuzzy_input = pd.DataFrame()

    fuzzy_results = pd.DataFrame([
        {
            "farmer_index": 1,
            "farmer_product_name": "Fresh Tomato",
            "catalogue_product_name": "Tomato Fresh",
            "similarity_score": 0.88,
        }
    ])

    summary = {
        "total_farmer_products": 2,
        "exact_matches": 0,
        "unmatched": 2,
        "fuzzy_candidates": 1,
    }

    return {
        "exact_results": exact_results,
        "fuzzy_input": fuzzy_input,
        "fuzzy_results": fuzzy_results,
        "summary": summary,
    }


# --------------------------------------------------
# Module 14.2.1 - Unmatched Product Tests
# --------------------------------------------------

def test_unmatched_report_contains_explanation():

    matching_results = _create_unmatched_test_data()

    report = MatchingReport()

    unmatched = report.build_unmatched_report(
        matching_results
    )

    assert not unmatched.empty

    assert "unmatched_reason" in unmatched.columns
    assert "recommended_action" in unmatched.columns
    assert "review_priority" in unmatched.columns

    assert unmatched["unmatched_reason"].notna().all()
    assert unmatched["recommended_action"].notna().all()

    assert (
        unmatched["review_priority"] == "HIGH"
    ).all()


def test_unmatched_report_identifies_fuzzy_candidates():

    matching_results = _create_unmatched_test_data()

    report = MatchingReport()

    unmatched = report.build_unmatched_report(
        matching_results
    )

    tomato_row = unmatched.loc[
        unmatched["farmer_product_name"] == "Fresh Tomato"
    ].iloc[0]

    assert "fuzzy candidates" in (
        tomato_row["unmatched_reason"].lower()
    )

    assert "verify" in (
        tomato_row["recommended_action"].lower()
    )


def test_unmatched_report_does_not_modify_input():

    matching_results = _create_unmatched_test_data()

    original = {
        key: value.copy(deep=True)
        if isinstance(value, pd.DataFrame)
        else value.copy()
        if isinstance(value, dict)
        else value
        for key, value in matching_results.items()
    }

    report = MatchingReport()

    report.build_unmatched_report(matching_results)

    pd.testing.assert_frame_equal(
        matching_results["exact_results"],
        original["exact_results"],
    )

    pd.testing.assert_frame_equal(
        matching_results["fuzzy_results"],
        original["fuzzy_results"],
    )


def test_unmatched_report_preserves_original_columns():

    matching_results = _create_unmatched_test_data()

    original_columns = (
        matching_results["exact_results"].columns.tolist()
    )

    report = MatchingReport()

    unmatched = report.build_unmatched_report(
        matching_results
    )

    for column in original_columns:
        assert column in unmatched.columns


# --------------------------------------------------
# Module 14.2.2 - Variant Review Tests
# --------------------------------------------------

def test_variant_review_contains_explanation():

    matching_results = _create_unmatched_test_data()

    matching_results["exact_results"] = pd.DataFrame([
        {
            "farmer_index": 3,
            "farmer_product_name": "Raw Banana",
            "match_status": "VARIANT_REVIEW",
            "matched_catalogue_index": None,
        }
    ])

    report = MatchingReport()

    review = report.build_review_report(
        matching_results
    )

    row = review.iloc[0]

    assert "review_reason" in review.columns
    assert "recommended_action" in review.columns
    assert "review_priority" in review.columns

    assert "variant" in row["review_reason"].lower()

    assert row["review_priority"] == "HIGH"


def test_variant_review_does_not_auto_approve():

    matching_results = _create_unmatched_test_data()

    matching_results["exact_results"] = pd.DataFrame([
        {
            "farmer_index": 3,
            "farmer_product_name": "Raw Banana",
            "match_status": "VARIANT_REVIEW",
            "matched_catalogue_index": None,
        }
    ])

    report = MatchingReport()

    review = report.build_review_report(
        matching_results
    )

    assert (
        review.iloc[0]["match_status"] == "VARIANT_REVIEW"
    )

    assert (
        "approve only after confirming"
        in review.iloc[0]["recommended_action"].lower()
    )


def test_variant_review_preserves_original_columns():

    matching_results = _create_unmatched_test_data()

    matching_results["exact_results"] = pd.DataFrame([
        {
            "farmer_index": 3,
            "farmer_product_name": "Raw Banana",
            "farmer_unit": "Piece",
            "match_status": "VARIANT_REVIEW",
            "matched_catalogue_index": None,
        }
    ])

    original_columns = (
        matching_results["exact_results"].columns.tolist()
    )

    report = MatchingReport()

    review = report.build_review_report(
        matching_results
    )

    for column in original_columns:
        assert column in review.columns


# --------------------------------------------------
# Module 14.2.3 - Unit Mismatch Tests
# --------------------------------------------------

def test_unit_mismatch_contains_explanation():

    matching_results = _create_unmatched_test_data()

    matching_results["exact_results"] = pd.DataFrame([
        {
            "farmer_index": 2,
            "farmer_product_name": "Yellow Capsicum",
            "farmer_unit": "kg",
            "match_status": "UNIT_MISMATCH",
            "matched_catalogue_index": None,
            "candidates": [
                {
                    "child_product_name": "250 grams",
                    "normalized_unit": "g",
                    "item_code": "22014",
                }
            ],
        }
    ])

    report = MatchingReport()

    review = report.build_review_report(
        matching_results
    )

    row = review.iloc[0]

    assert "review_reason" in review.columns
    assert "recommended_action" in review.columns
    assert "review_priority" in review.columns

    assert "kg" in row["review_reason"]
    assert "g" in row["review_reason"]
    assert "250 grams" in row["review_reason"]

    assert row["review_priority"] == "HIGH"


def test_unit_mismatch_recommends_conversion_verification():

    matching_results = _create_unmatched_test_data()

    matching_results["exact_results"] = pd.DataFrame([
        {
            "farmer_index": 2,
            "farmer_product_name": "Yellow Capsicum",
            "farmer_unit": "kg",
            "match_status": "UNIT_MISMATCH",
            "matched_catalogue_index": None,
            "candidates": [],
        }
    ])

    report = MatchingReport()

    review = report.build_review_report(
        matching_results
    )

    action = review.iloc[0]["recommended_action"]

    assert "conversion" in action
    assert "pack size" in action


def test_unit_mismatch_does_not_modify_input():

    matching_results = _create_unmatched_test_data()

    matching_results["exact_results"] = pd.DataFrame([
        {
            "farmer_index": 6,
            "farmer_product_name": "Papaya",
            "farmer_unit": "kg",
            "match_status": "UNIT_MISMATCH",
            "matched_catalogue_index": None,
            "candidates": [
                {
                    "child_product_name": "950 - 1050 gm",
                    "normalized_unit": "piece",
                    "item_code": "22016",
                }
            ],
        }
    ])

    original = (
        matching_results["exact_results"].copy(deep=True)
    )

    report = MatchingReport()

    report.build_review_report(matching_results)

    pd.testing.assert_frame_equal(
        matching_results["exact_results"],
        original,
    )


def test_unit_mismatch_preserves_original_columns():

    matching_results = _create_unmatched_test_data()

    matching_results["exact_results"] = pd.DataFrame([
        {
            "farmer_index": 6,
            "farmer_product_name": "Papaya",
            "farmer_unit": "kg",
            "match_status": "UNIT_MISMATCH",
            "matched_catalogue_index": None,
            "candidates": [
                {
                    "child_product_name": "950 - 1050 gm",
                    "normalized_unit": "piece",
                    "item_code": "22016",
                }
            ],
        }
    ])

    original_columns = (
        matching_results["exact_results"].columns.tolist()
    )

    report = MatchingReport()

    review = report.build_review_report(
        matching_results
    )

    for column in original_columns:
        assert column in review.columns


# --------------------------------------------------
# Module 14.2.4 - Ambiguous Match Tests
# --------------------------------------------------

def test_ambiguous_review_contains_detailed_explanation():

    matching_results = _create_unmatched_test_data()

    matching_results["exact_results"] = pd.DataFrame([
        {
            "farmer_index": 0,
            "farmer_product_name": "Papaya",
            "match_status": "AMBIGUOUS",
            "matched_catalogue_index": None,
        }
    ])

    report = MatchingReport()

    review = report.build_review_report(
        matching_results
    )

    row = review.iloc[0]

    assert row["match_status"] == "AMBIGUOUS"

    assert "ambiguous" in row["review_reason"].lower()

    assert pd.notna(row["recommended_action"])

    assert row["review_priority"] == "HIGH"


# --------------------------------------------------
# Module 14.2.4 - Invalid Input Tests
# --------------------------------------------------

def test_invalid_input_contains_detailed_explanation():

    matching_results = _create_unmatched_test_data()

    matching_results["exact_results"] = pd.DataFrame([
        {
            "farmer_index": 0,
            "farmer_product_name": "Unknown Product",
            "match_status": "INVALID_INPUT",
            "matched_catalogue_index": None,
        }
    ])

    report = MatchingReport()

    review = report.build_review_report(
        matching_results
    )

    row = review.iloc[0]

    assert row["match_status"] == "INVALID_INPUT"

    assert "invalid" in row["review_reason"].lower()

    assert "correct" in row["recommended_action"].lower()

    assert "do not approve" in row["recommended_action"].lower()

    assert row["review_priority"] == "HIGH"
