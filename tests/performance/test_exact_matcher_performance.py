
import pandas as pd

from src.matching.exact_matcher import ExactMatcher


def test_exact_matcher_handles_large_catalogue():
    """Verify exact matching with 10,000 catalogue records."""

    catalogue_size = 10_000
    farmer_size = 100

    catalogue_df = pd.DataFrame({
        "canonical_parent_name": [
            f"product_{i}" for i in range(catalogue_size)
        ],
        "canonical_child_name": [""] * catalogue_size,
        "normalized_unit": ["piece"] * catalogue_size,
        "product_id": [
            f"ID-{i}" for i in range(catalogue_size)
        ],
        "item_code": [
            f"CODE-{i}" for i in range(catalogue_size)
        ],
        "parent_product_name": [
            f"Product {i}" for i in range(catalogue_size)
        ],
        "child_product_name": [""] * catalogue_size,
    })

    farmer_df = pd.DataFrame({
        "canonical_farmer_name": [
            f"product_{i * 10}" for i in range(farmer_size)
        ],
        "normalized_unit": ["piece"] * farmer_size,
    })

    matcher = ExactMatcher()

    results = matcher.match_products(
        farmer_df,
        catalogue_df,
    )

    summary = matcher.get_summary(results)

    assert len(results) == farmer_size

    assert summary["total_farmer_products"] == farmer_size

    assert summary["exact_matches"] == farmer_size

    assert summary["unmatched_products"] == 0

    assert summary["ambiguous_matches"] == 0

    assert summary["unit_mismatches"] == 0

    assert summary["variant_reviews"] == 0

    assert summary["invalid_inputs"] == 0


def test_exact_matcher_handles_empty_farmer_dataframe():
    """Verify matching works when there are no farmer products."""

    catalogue_df = pd.DataFrame({
        "canonical_parent_name": ["spinach"],
        "canonical_child_name": [""],
        "normalized_unit": ["bundle"],
        "product_id": ["ID-1"],
        "item_code": ["CODE-1"],
        "parent_product_name": ["Spinach"],
        "child_product_name": [""],
    })

    farmer_df = pd.DataFrame({
        "canonical_farmer_name": pd.Series(dtype="object"),
        "normalized_unit": pd.Series(dtype="object"),
    })

    matcher = ExactMatcher()

    results = matcher.match_products(
        farmer_df,
        catalogue_df,
    )

    assert results == []

    summary = matcher.get_summary(results)

    assert summary["total_farmer_products"] == 0
    assert summary["exact_matches"] == 0
