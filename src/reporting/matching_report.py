
"""
Matching Report Generator

Creates structured reports from MatchingEngine results.

Reports:
    1. Matching Summary
    2. Exact Matching Results
    3. Fuzzy Matching Results
    4. Unmatched Products
    5. Manual Review Required

Module 14.2:
    - Explains unmatched product outcomes.
    - Identifies possible fuzzy candidates.
    - Recommends human review actions.
    - Assigns review priorities.
    - Explains variant review requirements.
    - Explains unit mismatch outcomes.
    - Recommends actions for ambiguous matches.
    - Recommends actions for invalid inputs.

Safety:
    - Does not modify input DataFrames.
    - Does not approve or apply any updates.
    - Preserves original matching decisions.
    - Does not treat fuzzy candidates as confirmed matches.
    - Does not automatically approve variant matches.
    - Does not perform automatic unit conversions.
"""

from pathlib import Path

import pandas as pd


class MatchingReportError(Exception):
    """Raised when matching report generation fails."""


class MatchingReport:

    SUMMARY_COLUMNS = [
        "metric",
        "count",
    ]

    REVIEW_STATUSES = {
        "AMBIGUOUS",
        "VARIANT_REVIEW",
        "UNIT_MISMATCH",
        "INVALID_INPUT",
    }

    def __init__(self):
        pass

    # --------------------------------------------------
    # 1. Validate matching results
    # --------------------------------------------------

    @staticmethod
    def _validate_results(matching_results):

        if not isinstance(matching_results, dict):
            raise MatchingReportError(
                "matching_results must be a dictionary."
            )

        required_keys = {
            "exact_results",
            "fuzzy_input",
            "fuzzy_results",
            "summary",
        }

        missing = required_keys - set(matching_results)

        if missing:
            raise MatchingReportError(
                f"Missing matching result keys: {sorted(missing)}"
            )

        for key in (
            "exact_results",
            "fuzzy_input",
            "fuzzy_results",
        ):

            if not isinstance(
                matching_results[key],
                pd.DataFrame,
            ):
                raise MatchingReportError(
                    f"{key} must be a pandas DataFrame."
                )

        if not isinstance(matching_results["summary"], dict):
            raise MatchingReportError(
                "summary must be a dictionary."
            )

    # --------------------------------------------------
    # 2. Build summary DataFrame
    # --------------------------------------------------

    def build_summary(self, matching_results):

        self._validate_results(matching_results)

        summary = matching_results["summary"]

        rows = [
            {
                "metric": metric,
                "count": count,
            }
            for metric, count in summary.items()
        ]

        return pd.DataFrame(
            rows,
            columns=self.SUMMARY_COLUMNS,
        )

    # --------------------------------------------------
    # 3. Find fuzzy candidates for an unmatched product
    # --------------------------------------------------

    @staticmethod
    def _get_fuzzy_candidates(
        farmer_index,
        fuzzy_results,
    ):
        """
        Retrieve fuzzy candidates belonging to one farmer row.

        Fuzzy candidates are suggestions only.
        They are never treated as confirmed matches.
        """

        if fuzzy_results.empty:
            return pd.DataFrame()

        if (
            farmer_index is None
            or pd.isna(farmer_index)
            or "farmer_index" not in fuzzy_results.columns
        ):
            return pd.DataFrame()

        return fuzzy_results.loc[
            fuzzy_results["farmer_index"] == farmer_index
        ].copy()

    # --------------------------------------------------
    # 4. Explain unmatched product
    # --------------------------------------------------

    @classmethod
    def _explain_unmatched_product(
        cls,
        row,
        fuzzy_results,
    ):
        """
        Recommend the next action for an unmatched product.
        """

        farmer_index = row.get("farmer_index")

        candidates = cls._get_fuzzy_candidates(
            farmer_index,
            fuzzy_results,
        )

        if not candidates.empty:

            return {
                "unmatched_reason": (
                    "No confirmed exact match. "
                    "Potential fuzzy candidates require verification."
                ),
                "recommended_action_type": (
                    "MANUAL_CANDIDATE_VERIFICATION"
                ),
                "recommended_action": (
                    "Review and verify the suggested catalogue "
                    "candidates. Compare product names, variants, "
                    "units, and pack details. Confirm the exact "
                    "product manually before creating or approving "
                    "any update."
                ),
                "review_priority": "HIGH",
            }

        return {
            "unmatched_reason": (
                "No confirmed catalogue match was identified "
                "by the matching workflow."
            ),
            "recommended_action_type": (
                "CATALOGUE_SEARCH_REQUIRED"
            ),
            "recommended_action": (
                "Search the catalogue manually. Check spelling, "
                "Hindi and English names, synonyms, product "
                "variants, and category. If no existing product "
                "is found, send the product for a separate new "
                "catalogue entry review."
            ),
            "review_priority": "HIGH",
        }

    # --------------------------------------------------
    # 5. Build unmatched products report
    # --------------------------------------------------

    def build_unmatched_report(self, matching_results):

        self._validate_results(matching_results)

        exact_results = matching_results["exact_results"]

        if exact_results.empty:
            return pd.DataFrame()

        if "match_status" not in exact_results.columns:
            raise MatchingReportError(
                "Exact results missing match_status column."
            )

        unmatched = exact_results.loc[
            exact_results["match_status"] == "UNMATCHED"
        ].copy()

        if unmatched.empty:
            return unmatched.reset_index(drop=True)

        fuzzy_results = matching_results["fuzzy_results"]

        explanations = unmatched.apply(
            lambda row: self._explain_unmatched_product(
                row,
                fuzzy_results,
            ),
            axis=1,
        )

        explanation_dataframe = pd.DataFrame(
            explanations.tolist(),
            index=unmatched.index,
        )

        unmatched = pd.concat(
            [
                unmatched,
                explanation_dataframe,
            ],
            axis=1,
        )

        return unmatched.reset_index(drop=True)

    # --------------------------------------------------
    # 6. Explain variant review
    # --------------------------------------------------

    @staticmethod
    def _explain_variant_review(row):
        """
        Explain why a product marked VARIANT_REVIEW
        requires human verification.
        """

        return {
            "review_reason": (
                "A possible product-level match requires "
                "verification of the specific product variant. "
                "The matching workflow has not confirmed "
                "the exact variant."
            ),
            "recommended_action_type": (
                "VARIANT_CONFIRMATION_REQUIRED"
            ),
            "recommended_action": (
                "Compare the farmer product with the catalogue "
                "product. Verify the child product name, size, "
                "weight, pack quantity, and unit where applicable. "
                "Approve only after confirming the exact variant."
            ),
            "review_priority": "HIGH",
        }

    # --------------------------------------------------
    # 7. Explain unit mismatch
    # --------------------------------------------------

    @staticmethod
    def _explain_unit_mismatch(row):
        """
        Explain unit mismatch using actual catalogue candidates.

        Candidate details are evidence for manual review only.
        No automatic unit conversion or matching is performed.
        """

        farmer_unit = row.get("farmer_unit")

        if farmer_unit is None or pd.isna(farmer_unit):
            farmer_unit = "Unknown"
        else:
            farmer_unit = str(farmer_unit)

        candidates = row.get("candidates", [])

        if not isinstance(candidates, list):
            candidates = []

        candidate_details = []

        for candidate in candidates:

            if not isinstance(candidate, dict):
                continue

            child_name = candidate.get(
                "child_product_name",
                "Unknown variant",
            )

            catalogue_unit = candidate.get(
                "normalized_unit",
                "Unknown",
            )

            item_code = candidate.get(
                "item_code",
                "Unknown",
            )

            candidate_details.append(
                f"{child_name} "
                f"(unit: {catalogue_unit}, item code: {item_code})"
            )

        if candidate_details:

            candidate_description = "; ".join(
                candidate_details
            )

            reason = (
                f"The farmer unit is '{farmer_unit}', but the "
                f"catalogue candidates have different normalized "
                f"units. Candidate details: {candidate_description}. "
                "The matching workflow could not confirm a "
                "unit-compatible product."
            )

        else:

            reason = (
                f"The farmer unit is '{farmer_unit}', but the "
                "available catalogue candidate unit information "
                "is insufficient to confirm compatibility."
            )

        return {
            "review_reason": reason,
            "recommended_action_type": (
                "UNIT_COMPATIBILITY_VERIFICATION"
            ),
            "recommended_action": (
                "Verify the farmer unit and catalogue unit. "
                "Check the candidate variant, pack size, and "
                "quantity. If units are convertible, establish "
                "and verify the exact conversion before review "
                "approval. Do not assume that one piece equals "
                "a fixed weight or that a pack represents one unit."
            ),
            "review_priority": "HIGH",
        }

    # --------------------------------------------------
    # 8. Explain ambiguous match
    # --------------------------------------------------

    @staticmethod
    def _explain_ambiguous_match(row):
        """
        Explain why an AMBIGUOUS match requires human selection.

        Multiple possible matches must not be treated as
        a confirmed product match.
        """

        return {
            "review_reason": (
                "The matching workflow identified an ambiguous "
                "product match. It could not confidently select "
                "one catalogue product."
            ),
            "recommended_action_type": (
                "MANUAL_MATCH_SELECTION"
            ),
            "recommended_action": (
                "Review all available catalogue candidates. "
                "Compare the parent product name, child product "
                "variant, item code, unit, and pack details. "
                "Select a product only after confirming that "
                "it represents the same product. Do not approve "
                "an update while the match remains ambiguous."
            ),
            "review_priority": "HIGH",
        }

    # --------------------------------------------------
    # 9. Explain invalid input
    # --------------------------------------------------

    @staticmethod
    def _explain_invalid_input(row):
        """
        Explain why invalid input must be corrected before
        matching or update approval.
        """

        return {
            "review_reason": (
                "The matching workflow identified invalid or "
                "incomplete input data. The product cannot safely "
                "proceed through the normal matching workflow."
            ),
            "recommended_action_type": (
                "SOURCE_DATA_CORRECTION"
            ),
            "recommended_action": (
                "Inspect the original farmer extract and correct "
                "the invalid or missing product information. "
                "Verify required product names, units, and "
                "quantity fields. Rerun validation and matching "
                "after correcting the source data. Do not approve "
                "or apply an update using invalid input."
            ),
            "review_priority": "HIGH",
        }

    # --------------------------------------------------
    # 10. Build manual review report
    # --------------------------------------------------

    def build_review_report(self, matching_results):

        self._validate_results(matching_results)

        exact_results = matching_results["exact_results"]

        if exact_results.empty:
            return pd.DataFrame()

        if "match_status" not in exact_results.columns:
            raise MatchingReportError(
                "Exact results missing match_status column."
            )

        review = exact_results.loc[
            exact_results["match_status"].isin(
                self.REVIEW_STATUSES
            )
        ].copy()

        if review.empty:
            return review.reset_index(drop=True)

        # Default explanation for statuses without a
        # specialized explanation.
        review["review_reason"] = review["match_status"]

        # ------------------------------------------
        # Variant review
        # ------------------------------------------

        variant_mask = (
            review["match_status"] == "VARIANT_REVIEW"
        )

        if variant_mask.any():

            explanations = review.loc[
                variant_mask
            ].apply(
                self._explain_variant_review,
                axis=1,
            )

            explanation_dataframe = pd.DataFrame(
                explanations.tolist(),
                index=review.index[variant_mask],
            )

            for column in explanation_dataframe.columns:
                review.loc[
                    variant_mask,
                    column,
                ] = explanation_dataframe[column]

        # ------------------------------------------
        # Unit mismatch
        # ------------------------------------------

        unit_mask = (
            review["match_status"] == "UNIT_MISMATCH"
        )

        if unit_mask.any():

            explanations = review.loc[
                unit_mask
            ].apply(
                self._explain_unit_mismatch,
                axis=1,
            )

            explanation_dataframe = pd.DataFrame(
                explanations.tolist(),
                index=review.index[unit_mask],
            )

            for column in explanation_dataframe.columns:
                review.loc[
                    unit_mask,
                    column,
                ] = explanation_dataframe[column]

        # ------------------------------------------
        # Ambiguous match
        # ------------------------------------------

        ambiguous_mask = (
            review["match_status"] == "AMBIGUOUS"
        )

        if ambiguous_mask.any():

            explanations = review.loc[
                ambiguous_mask
            ].apply(
                self._explain_ambiguous_match,
                axis=1,
            )

            explanation_dataframe = pd.DataFrame(
                explanations.tolist(),
                index=review.index[ambiguous_mask],
            )

            for column in explanation_dataframe.columns:
                review.loc[
                    ambiguous_mask,
                    column,
                ] = explanation_dataframe[column]

        # ------------------------------------------
        # Invalid input
        # ------------------------------------------

        invalid_mask = (
            review["match_status"] == "INVALID_INPUT"
        )

        if invalid_mask.any():

            explanations = review.loc[
                invalid_mask
            ].apply(
                self._explain_invalid_input,
                axis=1,
            )

            explanation_dataframe = pd.DataFrame(
                explanations.tolist(),
                index=review.index[invalid_mask],
            )

            for column in explanation_dataframe.columns:
                review.loc[
                    invalid_mask,
                    column,
                ] = explanation_dataframe[column]

        return review.reset_index(drop=True)

    # --------------------------------------------------
    # 11. Build fuzzy candidate report
    # --------------------------------------------------

    def build_fuzzy_report(self, matching_results):

        self._validate_results(matching_results)

        fuzzy_results = matching_results["fuzzy_results"]

        # Fuzzy results remain candidates, not confirmed matches.
        return fuzzy_results.copy().reset_index(drop=True)

    # --------------------------------------------------
    # 12. Generate all report DataFrames
    # --------------------------------------------------

    def generate_report(self, matching_results):

        self._validate_results(matching_results)

        return {
            "summary": self.build_summary(matching_results),

            "exact_matches": matching_results[
                "exact_results"
            ].copy().reset_index(drop=True),

            "fuzzy_candidates": self.build_fuzzy_report(
                matching_results
            ),

            "unmatched_products": self.build_unmatched_report(
                matching_results
            ),

            "manual_review": self.build_review_report(
                matching_results
            ),
        }

    # --------------------------------------------------
    # 13. Export report to Excel
    # --------------------------------------------------

    def export_report(
        self,
        matching_results,
        output_path="output/matching_report.xlsx",
    ):

        reports = self.generate_report(matching_results)

        output_path = Path(output_path)

        if output_path.suffix.lower() != ".xlsx":
            raise MatchingReportError(
                "Output file must have an .xlsx extension."
            )

        if output_path.exists():
            raise MatchingReportError(
                f"Output file already exists: {output_path}"
            )

        output_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        sheet_names = {
            "summary": "Matching Summary",
            "exact_matches": "Exact Results",
            "fuzzy_candidates": "Fuzzy Candidates",
            "unmatched_products": "Unmatched Products",
            "manual_review": "Manual Review",
        }

        try:

            with pd.ExcelWriter(
                output_path,
                engine="openpyxl",
            ) as writer:

                for report_name, dataframe in reports.items():

                    dataframe.to_excel(
                        writer,
                        sheet_name=sheet_names[report_name],
                        index=False,
                    )

        except Exception as exc:

            if output_path.exists():
                output_path.unlink()

            raise MatchingReportError(
                f"Failed to export matching report: {exc}"
            ) from exc

        return {
            "status": "SUCCESS",
            "output_file": str(output_path),
            "sheets_created": list(sheet_names.values()),
            "total_sheets": len(sheet_names),
        }
