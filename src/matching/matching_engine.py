
import pandas as pd

from src.matching.exact_matcher import ExactMatcher
from src.matching.fuzzy_matcher import FuzzyMatcher


class MatchingEngine:
    """
    Coordinates exact and fuzzy product matching.

    Workflow:
        1. Run exact matching.
        2. Identify unmatched farmer products.
        3. Run fuzzy matching only on unmatched products.
        4. Combine results and generate a summary.

    Safety:
        - Fuzzy matches always require manual review.
        - Ambiguous matches are not sent to fuzzy matching.
        - Variant reviews are not sent to fuzzy matching.
        - Unit mismatches are not sent to fuzzy matching.
    """

    def __init__(
        self,
        exact_matcher=None,
        fuzzy_matcher=None,
    ):
        self.exact_matcher = exact_matcher or ExactMatcher()
        self.fuzzy_matcher = fuzzy_matcher or FuzzyMatcher()

    # --------------------------------------------------
    # 1. Validate inputs
    # --------------------------------------------------

    @staticmethod
    def _validate_dataframe(dataframe, name):
        """Validate that the supplied input is a DataFrame."""

        if not isinstance(dataframe, pd.DataFrame):
            raise TypeError(
                f"{name} must be a pandas DataFrame."
            )

    # --------------------------------------------------
    # 2. Run matching workflow
    # --------------------------------------------------

    def run(self, farmer_df, catalogue_df):
        """
        Execute exact and fuzzy matching.

        Fuzzy matching is performed only for products
        classified as UNMATCHED by the exact matcher.
        """

        self._validate_dataframe(farmer_df, "farmer_df")
        self._validate_dataframe(catalogue_df, "catalogue_df")

        # Step 1: Run exact matching.
        exact_records = self.exact_matcher.match_products(
            farmer_df,
            catalogue_df,
        )

        if not isinstance(exact_records, list):
            raise TypeError(
                "ExactMatcher.match_products() must return a list."
            )

        # Step 2: Convert exact results into a DataFrame.
        exact_results = pd.DataFrame(exact_records)

        # Step 3: Identify unmatched farmer indices.
        unmatched_indices = {
            result["farmer_index"]
            for result in exact_records
            if result["match_status"] == "UNMATCHED"
        }

        # Step 4: Select only unmatched farmer products.
        unmatched_mask = farmer_df.index.isin(
            unmatched_indices
        )

        fuzzy_input = farmer_df.loc[
            unmatched_mask
        ].copy()

        # Step 5: Run fuzzy matching only when required.
        if not fuzzy_input.empty:

            fuzzy_results = self.fuzzy_matcher.find_candidates(
                fuzzy_input,
                catalogue_df,
            )

        else:

            fuzzy_results = pd.DataFrame(
                columns=self.fuzzy_matcher.OUTPUT_COLUMNS
            )

        # Step 6: Generate combined summary.
        summary = self.get_summary(
            exact_records,
            fuzzy_results,
        )

        return {
            "exact_results": exact_results,
            "fuzzy_input": fuzzy_input,
            "fuzzy_results": fuzzy_results,
            "summary": summary,
        }

    # --------------------------------------------------
    # 3. Generate combined summary
    # --------------------------------------------------

    def get_summary(self, exact_records, fuzzy_results):
        """Combine exact and fuzzy matching statistics."""

        exact_summary = self.exact_matcher.get_summary(
            exact_records
        )

        fuzzy_summary = self.fuzzy_matcher.get_summary(
            fuzzy_results
        )

        return {
            "total_farmer_products": exact_summary.get(
                "total_farmer_products", 0
            ),

            "exact_matches": exact_summary.get(
                "exact_matches", 0
            ),

            "ambiguous_matches": exact_summary.get(
                "ambiguous_matches", 0
            ),

            "variant_reviews": exact_summary.get(
                "variant_reviews", 0
            ),

            "unit_mismatches": exact_summary.get(
                "unit_mismatches", 0
            ),

            "unmatched_products": exact_summary.get(
                "unmatched_products", 0
            ),

            "invalid_inputs": exact_summary.get(
                "invalid_inputs", 0
            ),

            "fuzzy_candidates": fuzzy_summary.get(
                "total_candidates", 0
            ),

            "fuzzy_high_similarity": fuzzy_summary.get(
                "high_similarity", 0
            ),

            "fuzzy_medium_similarity": fuzzy_summary.get(
                "medium_similarity", 0
            ),

            "fuzzy_low_similarity": fuzzy_summary.get(
                "low_similarity", 0
            ),

            "fuzzy_unit_compatible": fuzzy_summary.get(
                "unit_compatible_candidates", 0
            ),

            "fuzzy_unit_mismatches": fuzzy_summary.get(
                "unit_mismatch_candidates", 0
            ),

            "fuzzy_review_required": fuzzy_summary.get(
                "review_required", 0
            ),
        }
