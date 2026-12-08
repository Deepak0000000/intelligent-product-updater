
"""
Update Engine Integration

Coordinates:
1. Update proposals
2. Manual approval
3. Catalogue updater
4. Transaction manager
5. Audit logger

Safety:
- Only READY_FOR_REVIEW proposals can be approved.
- Only explicitly approved proposals are applied.
- Original catalogue is never modified.
- Duplicate proposal IDs are rejected.
- Stock updates must use bundles.
- Failed transactions are rolled back.
"""

import pandas as pd

from src.updates.catalogue_updater import CatalogueUpdater
from src.updates.transaction_manager import TransactionManager
from src.updates.audit_logger import AuditLogger


class UpdateEngineError(Exception):
    """Raised when an update engine operation fails."""


class UpdateEngine:

    REQUIRED_PROPOSAL_COLUMNS = {
        "proposal_id",
        "proposal_type",
        "item_code",
        "validation_status",
        "old_value",
        "new_value",
        "sale_price",
        "mrp",
        "current_stock",
        "delivered_quantity",
        "proposed_stock",
        "stock_unit",
        "delivered_unit",
    }

    def __init__(
        self,
        catalogue_updater=None,
        transaction_manager=None,
        audit_logger=None,
    ):

        self.catalogue_updater = (
            catalogue_updater or CatalogueUpdater()
        )

        self.transaction_manager = (
            transaction_manager or TransactionManager()
        )

        self.audit_logger = audit_logger or AuditLogger()

    @staticmethod
    def _is_missing(value):

        if value is None:
            return True

        try:
            result = pd.isna(value)

            if isinstance(result, bool):
                return result

        except (TypeError, ValueError):
            pass

        return False

    @staticmethod
    def _prepare_catalogue(catalogue):

        """
        Prepare a working catalogue for CatalogueUpdater.

        CatalogueUpdater expects a 'stock' column.
        The standardized catalogue may instead use
        'stock_quantity'.
        """

        working = catalogue.copy(deep=True)

        original_has_stock = "stock" in working.columns
        has_stock_quantity = "stock_quantity" in working.columns

        if not original_has_stock and not has_stock_quantity:
            raise UpdateEngineError(
                "Catalogue must contain stock or stock_quantity."
            )

        if original_has_stock and has_stock_quantity:

            if not working["stock"].equals(
                working["stock_quantity"]
            ):
                raise UpdateEngineError(
                    "stock and stock_quantity contain conflicting values."
                )

        if not original_has_stock:
            working["stock"] = working["stock_quantity"]

        return working, original_has_stock, has_stock_quantity

    @staticmethod
    def _restore_catalogue_schema(
        updated,
        original_has_stock,
        has_stock_quantity,
    ):

        """
        Restore the original catalogue column structure.

        If stock_quantity existed originally, synchronize it
        with the updated stock values.
        """

        result = updated.copy(deep=True)

        if has_stock_quantity:
            result["stock_quantity"] = result["stock"]

        if not original_has_stock:
            result = result.drop(columns=["stock"])

        return result

    @staticmethod
    def _proposal_to_updater_dict(row, approved_ids):

        proposal_id = str(row["proposal_id"]).strip()

        proposal_type = str(
            row["proposal_type"]
        ).strip().upper()

        validation_status = str(
            row["validation_status"]
        ).strip().upper()

        if proposal_type not in {"PRICE", "STOCK"}:
            raise UpdateEngineError(
                f"Unsupported proposal type: {proposal_type}"
            )

        if validation_status == "READY_FOR_REVIEW":

            approval_status = (
                "APPROVED"
                if proposal_id in approved_ids
                else "PENDING"
            )

        else:
            approval_status = "BLOCKED"

        item_code = row["item_code"]

        if UpdateEngine._is_missing(item_code):
            raise UpdateEngineError(
                f"Missing item code for proposal {proposal_id}."
            )

        item_code = str(item_code).strip()

        if not item_code:
            raise UpdateEngineError(
                f"Empty item code for proposal {proposal_id}."
            )

        if proposal_type == "PRICE":

            old_value = row["old_value"]

            if not isinstance(old_value, dict):
                raise UpdateEngineError(
                    f"Invalid old_value for price proposal {proposal_id}."
                )

            return {
                "proposal_id": proposal_id,
                "item_code": item_code,
                "update_type": "PRICE",
                "approval_status": approval_status,
                "current_sale_price": old_value.get(
                    "sale_price"
                ),
                "current_mrp": old_value.get("mrp"),
                "new_sale_price": row["sale_price"],
                "new_mrp": row["mrp"],
            }

        if proposal_type == "STOCK":

            return {
                "proposal_id": proposal_id,
                "item_code": item_code,
                "update_type": "STOCK",
                "approval_status": approval_status,
                "current_stock": row["current_stock"],
                "delivered_quantity": row["delivered_quantity"],
                "proposed_stock": row["proposed_stock"],
                "stock_unit": row["stock_unit"],
                "delivered_unit": row["delivered_unit"],
            }

    @staticmethod
    def _get_product_name(row):

        if "product_name" not in row.index:
            return None

        value = row["product_name"]

        if UpdateEngine._is_missing(value):
            return None

        return str(value).strip()

    def execute(
        self,
        catalogue,
        proposals,
        approved_proposal_ids=None,
    ):

        """
        Execute approved update proposals.

        Parameters
        ----------
        catalogue : pandas.DataFrame
            Standardized catalogue.

        proposals : pandas.DataFrame
            Proposal DataFrame following the expected schema.

        approved_proposal_ids : list or set
            Proposal IDs explicitly approved by the user.

        Returns
        -------
        dict
            Transaction ID, updated catalogue, execution results,
            audit summary and transaction status.
        """

        if not isinstance(catalogue, pd.DataFrame):
            raise UpdateEngineError(
                "Catalogue must be a pandas DataFrame."
            )

        if catalogue.empty:
            raise UpdateEngineError(
                "Catalogue cannot be empty."
            )

        if not isinstance(proposals, pd.DataFrame):
            raise UpdateEngineError(
                "Proposals must be a pandas DataFrame."
            )

        missing_columns = (
            self.REQUIRED_PROPOSAL_COLUMNS
            - set(proposals.columns)
        )

        if missing_columns:
            raise UpdateEngineError(
                "Missing proposal columns: "
                f"{sorted(missing_columns)}"
            )

        if proposals.empty:
            raise UpdateEngineError(
                "No update proposals were provided."
            )

        if proposals["proposal_id"].isna().any():
            raise UpdateEngineError(
                "Proposal IDs cannot be missing."
            )

        proposal_ids = proposals["proposal_id"].astype(str).str.strip()

        if (proposal_ids == "").any():
            raise UpdateEngineError(
                "Proposal IDs cannot be empty."
            )

        if proposal_ids.duplicated().any():
            raise UpdateEngineError(
                "Duplicate proposal IDs are not allowed."
            )

        approved_ids = {
            str(value).strip()
            for value in (approved_proposal_ids or [])
        }

        unknown_ids = approved_ids - set(proposal_ids)

        if unknown_ids:
            raise UpdateEngineError(
                "Unknown approved proposal IDs: "
                f"{sorted(unknown_ids)}"
            )

        original_catalogue = catalogue.copy(deep=True)

        working_catalogue, original_has_stock, has_stock_quantity = (
            self._prepare_catalogue(catalogue)
        )

        updater_proposals = []
        product_names = {}

        for _, row in proposals.iterrows():

            proposal = self._proposal_to_updater_dict(
                row,
                approved_ids,
            )

            updater_proposals.append(proposal)

            product_names[proposal["proposal_id"]] = (
                self._get_product_name(row)
            )

        # Start transaction.
        transaction_id = self.transaction_manager.start_transaction(
            working_catalogue
        )

        try:

            # Step 1: Log all proposals.
            for proposal in updater_proposals:

                self.audit_logger.log_proposal(
                    proposal,
                    transaction_id=transaction_id,
                    product_name=product_names.get(
                        proposal["proposal_id"]
                    ),
                )

            # Step 2: Apply approved proposals.
            working_updated_catalogue, results = (
                self.catalogue_updater.apply_approved_proposals(
                    working_catalogue,
                    updater_proposals,
                )
            )

            # Step 3: Verify original catalogue was not modified.
            if not catalogue.equals(original_catalogue):
                raise UpdateEngineError(
                    "Original catalogue was modified."
                )

            # Step 4: Log execution results.
            proposal_lookup = {
                proposal["proposal_id"]: proposal
                for proposal in updater_proposals
            }

            for result in results:

                proposal_id = str(
                    result.get("proposal_id", "")
                )

                proposal = proposal_lookup.get(proposal_id)

                if proposal is None:
                    raise UpdateEngineError(
                        f"Unknown result proposal ID: {proposal_id}"
                    )

                self.audit_logger.log_result(
                    proposal,
                    result,
                    transaction_id=transaction_id,
                    product_name=product_names.get(proposal_id),
                )

            # Step 5: Commit transaction.
            transaction_result = (
                self.transaction_manager.commit_transaction(
                    transaction_id,
                    working_updated_catalogue,
                )
            )

            # Step 6: Restore original column structure.
            updated_catalogue = self._restore_catalogue_schema(
                working_updated_catalogue,
                original_has_stock,
                has_stock_quantity,
            )

            return {
                "transaction_id": transaction_id,
                "updated_catalogue": updated_catalogue,
                "execution_results": results,
                "audit_summary": self.audit_logger.get_summary(),
                "transaction_result": transaction_result,
                "original_catalogue_unchanged": catalogue.equals(
                    original_catalogue
                ),
            }

        except Exception as exc:

            # Attempt rollback if the transaction is still active.
            try:

                self.transaction_manager.rollback_transaction(
                    transaction_id,
                    error=str(exc),
                )

            except Exception as rollback_error:

                raise UpdateEngineError(
                    f"Update failed: {exc}. "
                    f"Rollback also failed: {rollback_error}"
                ) from exc

            # Record transaction rollback in the audit history.
            try:

                self.audit_logger.log_event(
                    event_type="TRANSACTION_ROLLED_BACK",
                    transaction_id=transaction_id,
                    execution_status="ROLLED_BACK",
                    reason=str(exc),
                )

            except Exception:
                pass

            raise UpdateEngineError(
                "Update execution failed. "
                f"Transaction rolled back. Reason: {exc}"
            ) from exc
