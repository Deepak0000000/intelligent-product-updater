
import pandas as pd
from rapidfuzz import fuzz, process


class FuzzyMatcher:
    """
    Generates fuzzy product matching candidates.

    All fuzzy matches require manual review.
    No fuzzy match is automatically approved.
    """

    OUTPUT_COLUMNS = [
        "farmer_product_name",
        "farmer_unit",
        "candidate_parent_name",
        "candidate_child_name",
        "candidate_unit",
        "item_code",
        "similarity_score",
        "unit_match",
        "candidate_type",
        "review_status",
        "match_reason",
    ]

    def __init__(
        self,
        min_score=70,
        high_confidence_score=85,
        medium_confidence_score=75,
        max_candidates=5,
    ):
        if not 0 <= min_score <= 100:
            raise ValueError("min_score must be between 0 and 100.")

        if not 0 <= medium_confidence_score <= 100:
            raise ValueError(
                "medium_confidence_score must be between 0 and 100."
            )

        if not 0 <= high_confidence_score <= 100:
            raise ValueError(
                "high_confidence_score must be between 0 and 100."
            )

        if medium_confidence_score > high_confidence_score:
            raise ValueError(
                "Medium confidence score cannot exceed high confidence score."
            )

        if (
            not isinstance(max_candidates, int)
            or isinstance(max_candidates, bool)
            or max_candidates < 1
        ):
            raise ValueError("max_candidates must be at least 1.")

        self.min_score = min_score
        self.high_confidence_score = high_confidence_score
        self.medium_confidence_score = medium_confidence_score
        self.max_candidates = max_candidates

    # --------------------------------------------------
    # 1. Clean text
    # --------------------------------------------------

    @staticmethod
    def _clean_text(value):
        """Convert text to lowercase and remove extra spaces."""

        if pd.isna(value):
            return ""

        return " ".join(str(value).lower().strip().split())

    # --------------------------------------------------
    # 2. Validate input columns
    # --------------------------------------------------

    @staticmethod
    def _validate_columns(dataframe, required_columns, dataframe_name):
        """Validate required dataframe columns."""

        missing_columns = [
            column
            for column in required_columns
            if column not in dataframe.columns
        ]

        if missing_columns:
            raise ValueError(
                f"{dataframe_name} is missing required columns: "
                f"{missing_columns}"
            )

    # --------------------------------------------------
    # 3. Determine confidence level
    # --------------------------------------------------

    def _get_candidate_type(self, score):
        """Classify candidate using its similarity score."""

        if score >= self.high_confidence_score:
            return "HIGH_SIMILARITY"

        if score >= self.medium_confidence_score:
            return "MEDIUM_SIMILARITY"

        return "LOW_SIMILARITY"

    # --------------------------------------------------
    # 4. Preprocess catalogue once
    # --------------------------------------------------

    def _prepare_catalogue(self, catalogue_df):
        """
        Prepare catalogue records and parent-name groups.

        Each catalogue row is normalized only once.
        Original catalogue data is not modified.
        """

        parent_position = catalogue_df.columns.get_loc(
            "canonical_parent_name"
        )

        child_position = catalogue_df.columns.get_loc(
            "canonical_child_name"
        )

        unit_position = catalogue_df.columns.get_loc(
            "normalized_unit"
        )

        item_code_position = (
            catalogue_df.columns.get_loc("item_code")
            if "item_code" in catalogue_df.columns
            else None
        )

        parent_groups = {}
        unique_parent_names = []

        selected_positions = [
            parent_position,
            child_position,
            unit_position,
        ]

        if item_code_position is not None:
            selected_positions.append(item_code_position)

        for values in catalogue_df.iloc[
            :, selected_positions
        ].itertuples(index=False, name=None):

            parent_name = values[0]
            child_name = values[1]
            candidate_unit = self._clean_text(values[2])

            item_code = (
                values[3]
                if item_code_position is not None
                else None
            )

            clean_parent = self._clean_text(parent_name)

            if not clean_parent:
                continue

            if clean_parent not in parent_groups:
                parent_groups[clean_parent] = []
                unique_parent_names.append(clean_parent)

            if pd.isna(child_name):
                child_name = ""

            if pd.isna(item_code):
                item_code = None

            parent_groups[clean_parent].append(
                (
                    parent_name,
                    child_name,
                    candidate_unit,
                    item_code,
                )
            )

        return unique_parent_names, parent_groups

    # --------------------------------------------------
    # 5. Find fuzzy matching candidates
    # --------------------------------------------------

    def find_candidates(self, farmer_df, catalogue_df):
        """
        Find possible catalogue matches for farmer products.

        Farmer columns:
            canonical_farmer_name
            normalized_unit

        Catalogue columns:
            canonical_parent_name
            canonical_child_name
            normalized_unit

        Returns:
            DataFrame containing possible matches.
        """

        if not isinstance(farmer_df, pd.DataFrame):
            raise TypeError("farmer_df must be a pandas DataFrame.")

        if not isinstance(catalogue_df, pd.DataFrame):
            raise TypeError("catalogue_df must be a pandas DataFrame.")

        self._validate_columns(
            farmer_df,
            [
                "canonical_farmer_name",
                "normalized_unit",
            ],
            "Farmer dataframe",
        )

        self._validate_columns(
            catalogue_df,
            [
                "canonical_parent_name",
                "canonical_child_name",
                "normalized_unit",
            ],
            "Catalogue dataframe",
        )

        if farmer_df.empty or catalogue_df.empty:
            return pd.DataFrame(columns=self.OUTPUT_COLUMNS)

        # Prepare catalogue data once.
        unique_parent_names, parent_groups = (
            self._prepare_catalogue(catalogue_df)
        )

        if not unique_parent_names:
            return pd.DataFrame(columns=self.OUTPUT_COLUMNS)

        # Get farmer column positions.
        farmer_name_position = farmer_df.columns.get_loc(
            "canonical_farmer_name"
        )

        farmer_unit_position = farmer_df.columns.get_loc(
            "normalized_unit"
        )

        results = []

        # Process farmer records without iterrows().
        farmer_values = farmer_df.iloc[
            :, [farmer_name_position, farmer_unit_position]
        ].itertuples(index=False, name=None)

        for farmer_values_row in farmer_values:

            farmer_name = self._clean_text(
                farmer_values_row[0]
            )

            farmer_unit = self._clean_text(
                farmer_values_row[1]
            )

            if not farmer_name:
                continue

            # Find similar parent product names.
            matches = process.extract(
                farmer_name,
                unique_parent_names,
                scorer=fuzz.ratio,
                score_cutoff=self.min_score,
                limit=self.max_candidates,
            )

            # Process all variants belonging to selected parents.
            for candidate_name, score, _ in matches:

                candidate_records = parent_groups[candidate_name]

                candidate_type = self._get_candidate_type(score)

                rounded_score = round(float(score), 2)

                for (
                    original_parent,
                    child_name,
                    candidate_unit,
                    item_code,
                ) in candidate_records:

                    unit_match = (
                        farmer_unit == candidate_unit
                        and farmer_unit != ""
                    )

                    if unit_match:
                        match_reason = (
                            "Name similarity and unit compatible"
                        )

                    elif not farmer_unit or not candidate_unit:
                        match_reason = "Unit information missing"

                    else:
                        match_reason = (
                            "Unit mismatch - manual review required"
                        )

                    results.append(
                        {
                            "farmer_product_name": farmer_name,
                            "farmer_unit": farmer_unit,
                            "candidate_parent_name": original_parent,
                            "candidate_child_name": child_name,
                            "candidate_unit": candidate_unit,
                            "item_code": item_code,
                            "similarity_score": rounded_score,
                            "unit_match": unit_match,
                            "candidate_type": candidate_type,
                            "review_status": "REVIEW_REQUIRED",
                            "match_reason": match_reason,
                        }
                    )

        if not results:
            return pd.DataFrame(columns=self.OUTPUT_COLUMNS)

        results_df = pd.DataFrame(
            results,
            columns=self.OUTPUT_COLUMNS,
        )

        # Preserve existing sorting behavior.
        results_df = results_df.sort_values(
            by=[
                "farmer_product_name",
                "similarity_score",
                "unit_match",
            ],
            ascending=[True, False, False],
        ).reset_index(drop=True)

        return results_df

    # --------------------------------------------------
    # 6. Generate summary
    # --------------------------------------------------

    def get_summary(self, results_df):
        """Generate fuzzy matching summary statistics."""

        if not isinstance(results_df, pd.DataFrame):
            raise TypeError("results_df must be a pandas DataFrame.")

        if results_df.empty:
            return {
                "total_candidates": 0,
                "high_similarity": 0,
                "medium_similarity": 0,
                "low_similarity": 0,
                "unit_compatible_candidates": 0,
                "unit_mismatch_candidates": 0,
                "review_required": 0,
            }

        required_columns = [
            "candidate_type",
            "unit_match",
            "review_status",
        ]

        self._validate_columns(
            results_df,
            required_columns,
            "Fuzzy results dataframe",
        )

        summary = {
            "total_candidates": len(results_df),

            "high_similarity": int(
                (
                    results_df["candidate_type"]
                    == "HIGH_SIMILARITY"
                ).sum()
            ),

            "medium_similarity": int(
                (
                    results_df["candidate_type"]
                    == "MEDIUM_SIMILARITY"
                ).sum()
            ),

            "low_similarity": int(
                (
                    results_df["candidate_type"]
                    == "LOW_SIMILARITY"
                ).sum()
            ),

            "unit_compatible_candidates": int(
                results_df["unit_match"].sum()
            ),

            "unit_mismatch_candidates": int(
                (~results_df["unit_match"]).sum()
            ),

            "review_required": int(
                (
                    results_df["review_status"]
                    == "REVIEW_REQUIRED"
                ).sum()
            ),
        }

        return summary
