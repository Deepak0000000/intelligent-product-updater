
"""
Transaction Manager

Provides safe transaction handling for catalogue updates.

Supports:
- Transaction creation
- Catalogue snapshots
- Commit
- Rollback
- Transaction status tracking
- Protection against partial updates
"""

from copy import deepcopy
from datetime import datetime, timezone
from uuid import uuid4

import pandas as pd


class TransactionError(Exception):
    """Raised when a transaction operation fails."""


class TransactionManager:

    VALID_STATUSES = {
        "STARTED",
        "COMMITTED",
        "ROLLED_BACK",
    }

    def __init__(self):

        self.transactions = {}
        self.active_transaction_id = None

    def start_transaction(self, catalogue):

        if not isinstance(catalogue, pd.DataFrame):
            raise TransactionError(
                "Catalogue must be a pandas DataFrame."
            )

        if catalogue.empty:
            raise TransactionError(
                "Cannot start a transaction with an empty catalogue."
            )

        if self.active_transaction_id is not None:
            raise TransactionError(
                "Another transaction is already active."
            )

        transaction_id = str(uuid4())

        snapshot = catalogue.copy(deep=True)

        transaction = {
            "transaction_id": transaction_id,
            "status": "STARTED",
            "started_at": datetime.now(timezone.utc).isoformat(),
            "completed_at": None,
            "original_catalogue": snapshot,
            "updated_catalogue": None,
            "error": None,
        }

        self.transactions[transaction_id] = transaction

        self.active_transaction_id = transaction_id

        return transaction_id

    def get_transaction(self, transaction_id):

        if transaction_id not in self.transactions:
            raise TransactionError(
                f"Transaction not found: {transaction_id}"
            )

        transaction = self.transactions[transaction_id]

        # Do not expose internal mutable snapshots.
        result = {
            key: deepcopy(value)
            for key, value in transaction.items()
        }

        return result

    def commit_transaction(
        self,
        transaction_id,
        updated_catalogue,
    ):

        transaction = self._get_active_transaction(
            transaction_id
        )

        if not isinstance(updated_catalogue, pd.DataFrame):
            raise TransactionError(
                "Updated catalogue must be a DataFrame."
            )

        original = transaction["original_catalogue"]

        if list(updated_catalogue.columns) != list(original.columns):
            raise TransactionError(
                "Updated catalogue columns do not match original catalogue."
            )

        if not updated_catalogue.index.equals(original.index):
            raise TransactionError(
                "Updated catalogue index does not match original catalogue."
            )

        transaction["updated_catalogue"] = (
            updated_catalogue.copy(deep=True)
        )

        transaction["status"] = "COMMITTED"

        transaction["completed_at"] = (
            datetime.now(timezone.utc).isoformat()
        )

        self.active_transaction_id = None

        return {
            "transaction_id": transaction_id,
            "status": "COMMITTED",
            "message": "Transaction committed successfully.",
        }

    def rollback_transaction(
        self,
        transaction_id,
        error=None,
    ):

        transaction = self._get_active_transaction(
            transaction_id
        )

        restored_catalogue = (
            transaction["original_catalogue"].copy(deep=True)
        )

        transaction["updated_catalogue"] = None

        transaction["status"] = "ROLLED_BACK"

        transaction["error"] = (
            str(error) if error is not None else None
        )

        transaction["completed_at"] = (
            datetime.now(timezone.utc).isoformat()
        )

        self.active_transaction_id = None

        return {
            "transaction_id": transaction_id,
            "status": "ROLLED_BACK",
            "restored_catalogue": restored_catalogue,
            "message": "Transaction rolled back successfully.",
        }

    def _get_active_transaction(self, transaction_id):

        if transaction_id not in self.transactions:
            raise TransactionError(
                f"Transaction not found: {transaction_id}"
            )

        if self.active_transaction_id != transaction_id:
            raise TransactionError(
                "Transaction is not active."
            )

        transaction = self.transactions[transaction_id]

        if transaction["status"] != "STARTED":
            raise TransactionError(
                "Transaction is no longer active."
            )

        return transaction

    def get_summary(self):

        summary = {
            "total_transactions": len(self.transactions),
            "started": 0,
            "committed": 0,
            "rolled_back": 0,
        }

        for transaction in self.transactions.values():

            status = transaction["status"]

            if status == "STARTED":
                summary["started"] += 1

            elif status == "COMMITTED":
                summary["committed"] += 1

            elif status == "ROLLED_BACK":
                summary["rolled_back"] += 1

        return summary
