
"""
Update Proposal Engine

Prepares price and stock update proposals from exact matching results.

Safety:
- Never modifies the original catalogue.
- Only EXACT_MATCH records are eligible.
- Duplicate item codes are blocked.
- Existing invalid catalogue prices are blocked.
- Unchanged prices do not generate unnecessary proposals.
- Stock is calculated in bundles only.
- Manual approval is always required.
"""

import math

import pandas as pd

from src.validation.update_validator import UpdateValidator


class UpdateProposalError(Exception):
    """Raised when proposal generation receives invalid input."""


class UpdateProposal:

    PROPOSAL_COLUMNS = [
        "proposal_id",
        "proposal_type",
        "farmer_index",
        "catalogue_index",
        "item_code",
        "product_name",
        "old_value",
        "new_value",
        "current_stock",
        "delivered_quantity",
        "proposed_stock",
        "stock_unit",
        "delivered_unit",
        "sale_price",
        "mrp",
        "validation_status",
        "approval_status",
        "issues",
        "message",
    ]

    def __init__(self):
        self.validator = UpdateValidator()

    # -------------------------------------------------
    # Helper methods
    # -------------------------------------------------

    @staticmethod
    def _to_float(value):

        if value is None:
            return None

        try:
            if pd.isna(value):
                return None

            number = float(value)

            if not math.isfinite(number):
                return None

            return number

        except (TypeError, ValueError):
            return None

    @staticmethod
    def _is_bundle(unit):

        if unit is None:
            return False

        return str(unit).strip().lower() in {
            "bundle",
            "bundles",
        }

    @staticmethod
    def _records(matching_results):

        if isinstance(matching_results, pd.DataFrame):
            return matching_results.to_dict("records")

        if isinstance(matching_results, list):
            return matching_results

        raise UpdateProposalError(
            "Matching results must be a DataFrame or list."
        )

    @staticmethod
    def _get_row(dataframe, index):

        try:
            row = dataframe.loc[index]

            if isinstance(row, pd.DataFrame):
                return None

            return row

        except (KeyError, TypeError, IndexError):
            return None

    @staticmethod
    def _duplicate_item_codes(catalogue_df):

        if "item_code" not in catalogue_df.columns:
            raise UpdateProposalError(
                "Catalogue is missing item_code column."
            )

        codes = (
            catalogue_df["item_code"]
            .dropna()
            .astype(str)
            .str.strip()
        )

        codes = codes[codes != ""]

        return set(
            codes[codes.duplicated(keep=False)].tolist()
        )

    # -------------------------------------------------
    # Price comparison
    # -------------------------------------------------

    @staticmethod
    def _prices_unchanged(
        current_sale_price,
        current_mrp,
        new_sale_price,
        new_mrp,
    ):
        """
        Return True only when both existing and new prices
        are available and both values are unchanged.
        """

        values = [
            current_sale_price,
            current_mrp,
            new_sale_price,
            new_mrp,
        ]

        if any(value is None for value in values):
            return False

        sale_price_unchanged = math.isclose(
            current_sale_price,
            new_sale_price,
            rel_tol=1e-9,
            abs_tol=1e-9,
        )

        mrp_unchanged = math.isclose(
            current_mrp,
            new_mrp,
            rel_tol=1e-9,
            abs_tol=1e-9,
        )

        return (
            sale_price_unchanged
            and mrp_unchanged
        )

    # -------------------------------------------------
    # Proposal ID generation
    # -------------------------------------------------

    @staticmethod
    def _make_proposal_id(
        proposal_type,
        farmer_index,
        catalogue_index,
    ):

        def normalize_index(value):

            try:
                number = float(value)

                if not math.isfinite(number):
                    raise ValueError

                if number.is_integer():
                    return str(int(number))

                return str(number)

            except (TypeError, ValueError):
                raise UpdateProposalError(
                    f"Invalid proposal index: {value}"
                )

        farmer_id = normalize_index(farmer_index)
        catalogue_id = normalize_index(catalogue_index)

        return (
            f"{proposal_type}-"
            f"{farmer_id}-"
            f"{catalogue_id}"
        )

    @staticmethod
    def _blocked_result(reason):

        return {
            "validation_status": "BLOCKED",
            "approval_status": "BLOCKED",
            "issues": [reason],
            "message": reason,
        }

    # -------------------------------------------------
    # Price proposal
    # -------------------------------------------------

    def _create_price_proposal(
        self,
        farmer_row,
        catalogue_row,
        farmer_index,
        catalogue_index,
        item_code,
        product_name,
        duplicate_codes,
    ):

        sale_price = self._to_float(
            farmer_row.get("sale_price")
        )

        mrp = self._to_float(
            farmer_row.get("mrp")
        )

        # No price data available.
        if sale_price is None and mrp is None:
            return None

        current_sale_price = self._to_float(
            catalogue_row.get("sale_price")
        )

        current_mrp = self._to_float(
            catalogue_row.get("mrp")
        )

        # Skip unnecessary proposals when both prices
        # are already equal to their catalogue values.
        if self._prices_unchanged(
            current_sale_price=current_sale_price,
            current_mrp=current_mrp,
            new_sale_price=sale_price,
            new_mrp=mrp,
        ):
            return None

        proposal = {
            "proposal_id": self._make_proposal_id(
                "PRICE",
                farmer_index,
                catalogue_index,
            ),
            "proposal_type": "PRICE",
            "farmer_index": farmer_index,
            "catalogue_index": catalogue_index,
            "item_code": item_code,
            "product_name": product_name,
            "old_value": {
                "sale_price": current_sale_price,
                "mrp": current_mrp,
            },
            "new_value": {
                "sale_price": sale_price,
                "mrp": mrp,
            },
            "current_stock": None,
            "delivered_quantity": None,
            "proposed_stock": None,
            "stock_unit": None,
            "delivered_unit": None,
            "sale_price": sale_price,
            "mrp": mrp,
        }

        # Block duplicate item codes.
        if item_code in duplicate_codes:

            proposal.update(
                self._blocked_result(
                    "Duplicate item code. Manual investigation required."
                )
            )

            return proposal

        # Do not silently correct existing catalogue errors.
        if (
            current_sale_price is not None
            and current_mrp is not None
            and current_sale_price > current_mrp
        ):

            proposal.update(
                self._blocked_result(
                    "Existing catalogue sale price exceeds MRP. "
                    "Manual correction required."
                )
            )

            return proposal

        validation = self.validator.validate_price_update(
            {
                "match_status": "EXACT_MATCH",
                "item_code": item_code,
                "sale_price": sale_price,
                "mrp": mrp,
            }
        )

        validation_status = validation["status"]

        proposal.update(
            {
                "validation_status": validation_status,
                "approval_status": (
                    "PENDING"
                    if validation_status == "READY_FOR_REVIEW"
                    else "BLOCKED"
                ),
                "issues": validation.get("issues", []),
                "message": validation.get("message", ""),
            }
        )

        return proposal

    # -------------------------------------------------
    # Stock proposal
    # -------------------------------------------------

    def _create_stock_proposal(
        self,
        farmer_row,
        catalogue_row,
        farmer_index,
        catalogue_index,
        item_code,
        product_name,
        duplicate_codes,
        stock_semantics_confirmed,
    ):

        delivered_quantity = self._to_float(
            farmer_row.get("delivered_quantity")
        )

        # No delivered quantity available.
        if delivered_quantity is None:
            return None

        current_stock = self._to_float(
            catalogue_row.get("stock_quantity")
        )

        delivered_unit = str(
            farmer_row.get("unit", "")
        ).strip().lower()

        # Catalogue stock is measured in bundles.
        stock_unit = "bundle"

        proposal = {
            "proposal_id": self._make_proposal_id(
                "STOCK",
                farmer_index,
                catalogue_index,
            ),
            "proposal_type": "STOCK",
            "farmer_index": farmer_index,
            "catalogue_index": catalogue_index,
            "item_code": item_code,
            "product_name": product_name,
            "old_value": current_stock,
            "new_value": None,
            "current_stock": current_stock,
            "delivered_quantity": delivered_quantity,
            "proposed_stock": None,
            "stock_unit": stock_unit,
            "delivered_unit": delivered_unit,
            "sale_price": None,
            "mrp": None,
        }

        # Duplicate item codes must never receive automatic stock updates.
        if item_code in duplicate_codes:

            proposal.update(
                self._blocked_result(
                    "Duplicate item code. Stock update blocked."
                )
            )

            return proposal

        # Explicit confirmation of stock semantics is mandatory.
        if not stock_semantics_confirmed:

            proposal.update(
                self._blocked_result(
                    "Catalogue stock semantics have not been confirmed."
                )
            )

            return proposal

        # Both quantities must represent bundles.
        if not self._is_bundle(delivered_unit):

            proposal.update(
                self._blocked_result(
                    "Delivered quantity must be measured in bundles."
                )
            )

            return proposal

        if current_stock is None:

            proposal.update(
                self._blocked_result(
                    "Current catalogue stock is missing or invalid."
                )
            )

            return proposal

        if delivered_quantity <= 0:

            proposal.update(
                self._blocked_result(
                    "Delivered quantity must be greater than zero."
                )
            )

            return proposal

        proposed_stock = current_stock + delivered_quantity

        proposal["proposed_stock"] = proposed_stock
        proposal["new_value"] = proposed_stock

        validation = self.validator.validate_stock_update(
            {
                "match_status": "EXACT_MATCH",
                "item_code": item_code,
                "current_stock": current_stock,
                "delivered_quantity": delivered_quantity,
                "proposed_stock": proposed_stock,
                "stock_unit": stock_unit,
                "delivered_unit": delivered_unit,
            }
        )

        validation_status = validation["status"]

        proposal.update(
            {
                "validation_status": validation_status,
                "approval_status": (
                    "PENDING"
                    if validation_status == "READY_FOR_REVIEW"
                    else "BLOCKED"
                ),
                "issues": validation.get("issues", []),
                "message": validation.get("message", ""),
            }
        )

        return proposal

    # -------------------------------------------------
    # Main proposal generation
    # -------------------------------------------------

    def generate_proposals(
        self,
        farmer_df,
        catalogue_df,
        matching_results,
        stock_semantics_confirmed=False,
    ):

        if not isinstance(farmer_df, pd.DataFrame):
            raise UpdateProposalError(
                "farmer_df must be a pandas DataFrame."
            )

        if not isinstance(catalogue_df, pd.DataFrame):
            raise UpdateProposalError(
                "catalogue_df must be a pandas DataFrame."
            )

        required_farmer_columns = {
            "sale_price",
            "mrp",
            "delivered_quantity",
            "unit",
        }

        required_catalogue_columns = {
            "item_code",
            "sale_price",
            "mrp",
            "stock_quantity",
        }

        missing_farmer = (
            required_farmer_columns - set(farmer_df.columns)
        )

        missing_catalogue = (
            required_catalogue_columns - set(catalogue_df.columns)
        )

        if missing_farmer:
            raise UpdateProposalError(
                f"Farmer columns missing: {sorted(missing_farmer)}"
            )

        if missing_catalogue:
            raise UpdateProposalError(
                f"Catalogue columns missing: {sorted(missing_catalogue)}"
            )

        duplicate_codes = self._duplicate_item_codes(
            catalogue_df
        )

        results = self._records(matching_results)

        proposals = []

        for match in results:

            match_status = match.get("match_status")

            # Only exact matches are eligible.
            if match_status != "EXACT_MATCH":
                continue

            farmer_index = match.get("farmer_index")

            catalogue_index = match.get(
                "matched_catalogue_index"
            )

            if farmer_index is None or catalogue_index is None:
                continue

            farmer_row = self._get_row(
                farmer_df,
                farmer_index,
            )

            catalogue_row = self._get_row(
                catalogue_df,
                catalogue_index,
            )

            if farmer_row is None or catalogue_row is None:
                continue

            item_code = str(
                catalogue_row.get("item_code", "")
            ).strip()

            if not item_code or item_code.lower() == "nan":
                continue

            product_name = (
                match.get("farmer_product_name")
                or match.get("matched_catalogue_name")
                or ""
            )

            # Price proposal is independent of stock proposal.
            price_proposal = self._create_price_proposal(
                farmer_row,
                catalogue_row,
                farmer_index,
                catalogue_index,
                item_code,
                product_name,
                duplicate_codes,
            )

            if price_proposal is not None:
                proposals.append(price_proposal)

            # Stock proposal can still be generated even when
            # the price proposal is skipped.
            stock_proposal = self._create_stock_proposal(
                farmer_row,
                catalogue_row,
                farmer_index,
                catalogue_index,
                item_code,
                product_name,
                duplicate_codes,
                stock_semantics_confirmed,
            )

            if stock_proposal is not None:
                proposals.append(stock_proposal)

        return pd.DataFrame(
            proposals,
            columns=self.PROPOSAL_COLUMNS,
        )

    # -------------------------------------------------
    # Proposal summary
    # -------------------------------------------------

    @staticmethod
    def get_summary(proposals):

        if not isinstance(proposals, pd.DataFrame):
            raise UpdateProposalError(
                "proposals must be a pandas DataFrame."
            )

        if proposals.empty:
            return {
                "total_proposals": 0,
                "price_proposals": 0,
                "stock_proposals": 0,
                "ready_for_review": 0,
                "blocked": 0,
                "pending_approval": 0,
            }

        return {
            "total_proposals": len(proposals),

            "price_proposals": int(
                (proposals["proposal_type"] == "PRICE").sum()
            ),

            "stock_proposals": int(
                (proposals["proposal_type"] == "STOCK").sum()
            ),

            "ready_for_review": int(
                (
                    proposals["validation_status"]
                    == "READY_FOR_REVIEW"
                ).sum()
            ),

            "blocked": int(
                (
                    proposals["validation_status"]
                    == "BLOCKED"
                ).sum()
            ),

            "pending_approval": int(
                (
                    proposals["approval_status"]
                    == "PENDING"
                ).sum()
            ),
        }
