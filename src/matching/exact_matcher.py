
import pandas as pd


class ExactMatcher:
    """
    Matches farmer products against catalogue products
    using exact parent product names and normalized units.

    Matching is precision-first:
    - Does not force fuzzy matches.
    - Does not select child variants automatically.
    - Identifies ambiguous catalogue records.
    - Identifies unit mismatches separately.
    """

    EXACT_MATCH = "EXACT_MATCH"
    AMBIGUOUS = "AMBIGUOUS"
    VARIANT_REVIEW = "VARIANT_REVIEW"
    UNIT_MISMATCH = "UNIT_MISMATCH"
    UNMATCHED = "UNMATCHED"
    INVALID_INPUT = "INVALID_INPUT"

    def __init__(self):
        self.results = []

    @staticmethod
    def _get_value(row, column, default=""):
        """Safely retrieve a value from a dictionary or dataframe row."""

        value = row.get(column, default)

        if pd.isna(value):
            return default

        return str(value).strip()

    @staticmethod
    def _validate_columns(farmer_df, catalogue_df):
        """Validate the required columns."""

        farmer_required = {
            "canonical_farmer_name",
            "normalized_unit"
        }

        catalogue_required = {
            "canonical_parent_name",
            "canonical_child_name",
            "normalized_unit"
        }

        missing_farmer = farmer_required - set(farmer_df.columns)
        missing_catalogue = catalogue_required - set(
            catalogue_df.columns
        )

        if missing_farmer:
            raise ValueError(
                f"Farmer dataframe is missing columns: "
                f"{sorted(missing_farmer)}"
            )

        if missing_catalogue:
            raise ValueError(
                f"Catalogue dataframe is missing columns: "
                f"{sorted(missing_catalogue)}"
            )

    def _build_catalogue_index(self, catalogue_df):
        """
        Build an optimized catalogue index.

        Uses lightweight dictionaries instead of storing pandas
        Series objects for every catalogue record.
        """

        catalogue_index = {}

        columns = list(catalogue_df.columns)
        column_positions = {
            column: position
            for position, column in enumerate(columns)
        }

        parent_position = column_positions[
            "canonical_parent_name"
        ]

        for position, values in enumerate(
            catalogue_df.itertuples(index=True, name=None)
        ):

            catalogue_label = values[0]
            row_values = values[1:]

            parent_name = self._get_value({
                "value": row_values[parent_position]
            }, "value")

            if not parent_name:
                continue

            row = {
                column: row_values[column_position]
                for column, column_position in column_positions.items()
            }

            catalogue_index.setdefault(
                parent_name,
                []
            ).append({
                "position": position,
                "catalogue_index": catalogue_label,
                "row": row
            })

        return catalogue_index

    def _candidate_details(self, candidates):
        """Return useful information about candidate records."""

        details = []

        for candidate in candidates:

            row = candidate["row"]

            details.append({
                "catalogue_index": candidate["catalogue_index"],
                "catalogue_position": candidate["position"],
                "product_id": self._get_value(
                    row,
                    "product_id"
                ),
                "item_code": self._get_value(
                    row,
                    "item_code"
                ),
                "parent_product_name": self._get_value(
                    row,
                    "parent_product_name"
                ),
                "child_product_name": self._get_value(
                    row,
                    "child_product_name"
                ),
                "canonical_child_name": self._get_value(
                    row,
                    "canonical_child_name"
                ),
                "normalized_unit": self._get_value(
                    row,
                    "normalized_unit"
                )
            })

        return details

    def _create_result(
        self,
        farmer_index,
        farmer_name,
        farmer_unit,
        status,
        candidates=None,
        matched_candidate=None,
        reason=""
    ):
        """Create a consistent result record."""

        candidates = candidates or []

        result = {
            "farmer_index": farmer_index,
            "farmer_product_name": farmer_name,
            "farmer_unit": farmer_unit,
            "match_status": status,
            "match_reason": reason,
            "candidate_count": len(candidates),
            "candidate_catalogue_indices": [
                candidate["catalogue_index"]
                for candidate in candidates
            ],
            "candidate_item_codes": [
                self._get_value(
                    candidate["row"],
                    "item_code"
                )
                for candidate in candidates
            ],
            "matched_catalogue_index": None,
            "matched_item_code": None,
            "matched_product_id": None,
            "matched_catalogue_name": None,
            "matched_child_name": None,
            "unit_match": False,
            "candidates": self._candidate_details(candidates)
        }

        if matched_candidate is not None:

            row = matched_candidate["row"]

            result.update({
                "matched_catalogue_index": (
                    matched_candidate["catalogue_index"]
                ),
                "matched_item_code": self._get_value(
                    row,
                    "item_code"
                ),
                "matched_product_id": self._get_value(
                    row,
                    "product_id"
                ),
                "matched_catalogue_name": self._get_value(
                    row,
                    "parent_product_name"
                ),
                "matched_child_name": self._get_value(
                    row,
                    "child_product_name"
                ),
                "unit_match": True
            })

        return result

    def match_products(self, farmer_df, catalogue_df):
        """
        Match farmer products against catalogue records.

        Returns one matching result for each farmer product.
        """

        self._validate_columns(
            farmer_df,
            catalogue_df
        )

        catalogue_index = self._build_catalogue_index(
            catalogue_df
        )

        self.results = []

        farmer_columns = list(farmer_df.columns)

        farmer_positions = {
            column: position
            for position, column in enumerate(farmer_columns)
        }

        name_position = farmer_positions[
            "canonical_farmer_name"
        ]

        unit_position = farmer_positions[
            "normalized_unit"
        ]

        for farmer_values in farmer_df.itertuples(
            index=True,
            name=None
        ):

            farmer_index = farmer_values[0]
            farmer_name = self._get_value({
                "value": farmer_values[name_position + 1]
            }, "value")

            farmer_unit = self._get_value({
                "value": farmer_values[unit_position + 1]
            }, "value")

            # Validate farmer input.
            if not farmer_name or not farmer_unit:

                self.results.append(
                    self._create_result(
                        farmer_index=farmer_index,
                        farmer_name=farmer_name,
                        farmer_unit=farmer_unit,
                        status=self.INVALID_INPUT,
                        reason="Farmer product name or unit is missing."
                    )
                )

                continue

            # Find exact parent-name candidates.
            candidates = catalogue_index.get(
                farmer_name,
                []
            )

            if not candidates:

                self.results.append(
                    self._create_result(
                        farmer_index=farmer_index,
                        farmer_name=farmer_name,
                        farmer_unit=farmer_unit,
                        status=self.UNMATCHED,
                        reason="No exact parent product name found."
                    )
                )

                continue

            # Compare normalized units.
            unit_matches = [
                candidate
                for candidate in candidates
                if self._get_value(
                    candidate["row"],
                    "normalized_unit"
                ) == farmer_unit
            ]

            if not unit_matches:

                self.results.append(
                    self._create_result(
                        farmer_index=farmer_index,
                        farmer_name=farmer_name,
                        farmer_unit=farmer_unit,
                        status=self.UNIT_MISMATCH,
                        candidates=candidates,
                        reason=(
                            "Product name matched, but no candidate "
                            "has the same normalized unit."
                        )
                    )
                )

                continue

            # Multiple records with the same parent and unit.
            if len(unit_matches) > 1:

                self.results.append(
                    self._create_result(
                        farmer_index=farmer_index,
                        farmer_name=farmer_name,
                        farmer_unit=farmer_unit,
                        status=self.AMBIGUOUS,
                        candidates=unit_matches,
                        reason=(
                            "Multiple catalogue records have the "
                            "same parent product name and unit."
                        )
                    )
                )

                continue

            candidate = unit_matches[0]

            child_variant = self._get_value(
                candidate["row"],
                "canonical_child_name"
            )

            # Never automatically select an unspecified variant.
            if child_variant:

                self.results.append(
                    self._create_result(
                        farmer_index=farmer_index,
                        farmer_name=farmer_name,
                        farmer_unit=farmer_unit,
                        status=self.VARIANT_REVIEW,
                        candidates=unit_matches,
                        reason=(
                            "Parent product and unit matched, "
                            "but the catalogue record has a child "
                            "variant that the farmer record does "
                            "not specify."
                        )
                    )
                )

                continue

            # Safe exact match.
            self.results.append(
                self._create_result(
                    farmer_index=farmer_index,
                    farmer_name=farmer_name,
                    farmer_unit=farmer_unit,
                    status=self.EXACT_MATCH,
                    candidates=unit_matches,
                    matched_candidate=candidate,
                    reason=(
                        "Exact parent product name and unit matched."
                    )
                )
            )

        return self.results

    def get_summary(self, results=None):
        """Return matching statistics."""

        results = self.results if results is None else results

        summary = {
            "total_farmer_products": len(results),
            "exact_matches": 0,
            "ambiguous_matches": 0,
            "variant_reviews": 0,
            "unit_mismatches": 0,
            "unmatched_products": 0,
            "invalid_inputs": 0
        }

        status_mapping = {
            self.EXACT_MATCH: "exact_matches",
            self.AMBIGUOUS: "ambiguous_matches",
            self.VARIANT_REVIEW: "variant_reviews",
            self.UNIT_MISMATCH: "unit_mismatches",
            self.UNMATCHED: "unmatched_products",
            self.INVALID_INPUT: "invalid_inputs"
        }

        for result in results:

            summary_key = status_mapping.get(
                result["match_status"]
            )

            if summary_key:
                summary[summary_key] += 1

        return summary
