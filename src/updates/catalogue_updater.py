
"""
Catalogue Updater

Applies manually approved price and stock proposals
to a copy of the catalogue DataFrame.

The original DataFrame is never modified.
"""

from copy import deepcopy

import pandas as pd


class CatalogueUpdateError(Exception):
    """Raised when a catalogue update cannot be applied."""


class CatalogueUpdater:

    REQUIRED_COLUMNS = [
        "item_code",
        "sale_price",
        "mrp",
        "stock",
    ]

    def __init__(self):
        self.applied_proposals = set()

    @staticmethod
    def _is_missing(value):
        try:
            return bool(pd.isna(value))
        except (TypeError, ValueError):
            return False

    @staticmethod
    def _to_number(value, field):
        try:
            number = float(value)
        except (TypeError, ValueError):
            raise CatalogueUpdateError(
                f"Invalid numeric value for {field}: {value}"
            )

        if pd.isna(number) or number == float("inf") or number == float("-inf"):
            raise CatalogueUpdateError(
                f"Non-finite numeric value for {field}."
            )

        return number

    def _validate_catalogue(self, catalogue):
        if not isinstance(catalogue, pd.DataFrame):
            raise CatalogueUpdateError(
                "Catalogue must be a pandas DataFrame."
            )

        missing = [
            column
            for column in self.REQUIRED_COLUMNS
            if column not in catalogue.columns
        ]

        if missing:
            raise CatalogueUpdateError(
                f"Missing catalogue columns: {missing}"
            )

        if catalogue.empty:
            raise CatalogueUpdateError(
                "Catalogue cannot be empty."
            )

    def _find_unique_row(self, catalogue, item_code):

        if self._is_missing(item_code) or not str(item_code).strip():
            raise CatalogueUpdateError(
                "Proposal has an empty item code."
            )

        matches = catalogue.index[
            catalogue["item_code"].astype(str).str.strip()
            == str(item_code).strip()
        ].tolist()

        if len(matches) == 0:
            raise CatalogueUpdateError(
                f"Item code not found: {item_code}"
            )

        if len(matches) > 1:
            raise CatalogueUpdateError(
                f"Duplicate item code blocked: {item_code}"
            )

        return matches[0]

    def apply_approved_proposals(
        self,
        catalogue,
        proposals,
    ):

        """
        Apply approved proposals to a copied catalogue.

        Expected proposal format:

        {
            "proposal_id": "P001",
            "item_code": "ITEM001",
            "update_type": "PRICE",
            "approval_status": "APPROVED",
            "new_sale_price": 100,
            "new_mrp": 120
        }

        Stock proposal:

        {
            "proposal_id": "S001",
            "item_code": "ITEM002",
            "update_type": "STOCK",
            "approval_status": "APPROVED",
            "current_stock": 10,
            "delivered_quantity": 5,
            "proposed_stock": 15,
            "stock_unit": "bundle",
            "delivered_unit": "bundle"
        }
        """

        self._validate_catalogue(catalogue)

        if not isinstance(proposals, (list, tuple)):
            raise CatalogueUpdateError(
                "Proposals must be a list or tuple."
            )

        updated_catalogue = catalogue.copy(deep=True)

        results = []

        for proposal in proposals:

            if not isinstance(proposal, dict):
                raise CatalogueUpdateError(
                    "Each proposal must be a dictionary."
                )

            proposal_id = proposal.get("proposal_id")

            if (
                self._is_missing(proposal_id)
                or not str(proposal_id).strip()
            ):
                raise CatalogueUpdateError(
                    "Every proposal requires a proposal_id."
                )

            proposal_id = str(proposal_id).strip()

            if proposal_id in self.applied_proposals:
                raise CatalogueUpdateError(
                    f"Proposal already applied: {proposal_id}"
                )

            if proposal.get("approval_status") != "APPROVED":
                results.append({
                    "proposal_id": proposal_id,
                    "status": "SKIPPED",
                    "reason": "Manual approval not granted.",
                })
                continue

            item_code = proposal.get("item_code")

            row_index = self._find_unique_row(
                updated_catalogue,
                item_code,
            )

            update_type = str(
                proposal.get("update_type", "")
            ).strip().upper()

            if update_type == "PRICE":

                new_sale_price = self._to_number(
                    proposal.get("new_sale_price"),
                    "new_sale_price",
                )

                new_mrp = self._to_number(
                    proposal.get("new_mrp"),
                    "new_mrp",
                )

                if new_sale_price < 0 or new_mrp < 0:
                    raise CatalogueUpdateError(
                        "Price values cannot be negative."
                    )

                if new_sale_price > new_mrp:
                    raise CatalogueUpdateError(
                        "Sale price cannot exceed MRP."
                    )

                updated_catalogue.at[
                    row_index, "sale_price"
                ] = new_sale_price

                updated_catalogue.at[
                    row_index, "mrp"
                ] = new_mrp

            elif update_type == "STOCK":

                stock_unit = str(
                    proposal.get("stock_unit", "")
                ).strip().lower()

                delivered_unit = str(
                    proposal.get("delivered_unit", "")
                ).strip().lower()

                if stock_unit != "bundle" or delivered_unit != "bundle":
                    raise CatalogueUpdateError(
                        "Stock updates require bundle-to-bundle quantities."
                    )

                current_stock = self._to_number(
                    proposal.get("current_stock"),
                    "current_stock",
                )

                delivered_quantity = self._to_number(
                    proposal.get("delivered_quantity"),
                    "delivered_quantity",
                )

                proposed_stock = self._to_number(
                    proposal.get("proposed_stock"),
                    "proposed_stock",
                )

                actual_stock = self._to_number(
                    updated_catalogue.at[
                        row_index, "stock"
                    ],
                    "catalogue stock",
                )

                if current_stock < 0 or delivered_quantity <= 0:
                    raise CatalogueUpdateError(
                        "Invalid stock quantities."
                    )

                if actual_stock != current_stock:
                    raise CatalogueUpdateError(
                        "Catalogue stock changed since proposal creation."
                    )

                if proposed_stock != current_stock + delivered_quantity:
                    raise CatalogueUpdateError(
                        "Proposed stock calculation is incorrect."
                    )

                updated_catalogue.at[
                    row_index, "stock"
                ] = proposed_stock

            else:
                raise CatalogueUpdateError(
                    f"Unsupported update type: {update_type}"
                )

            results.append({
                "proposal_id": proposal_id,
                "item_code": item_code,
                "status": "APPLIED",
                "update_type": update_type,
                "catalogue_index": row_index,
            })

        # Record successful proposal IDs only after the
        # entire batch has completed successfully.
        for result in results:
            if result["status"] == "APPLIED":
                self.applied_proposals.add(
                    result["proposal_id"]
                )

        return updated_catalogue, results
