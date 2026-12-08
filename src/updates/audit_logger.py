
"""
Audit Logger

Maintains an independent history of catalogue update events.

Features:
- Record proposals and execution results
- Record approvals, rejections and failures
- Filter audit history
- Export audit records to Excel
- Keep audit history separate from catalogue data
"""

from datetime import datetime, timezone
from pathlib import Path

import pandas as pd


class AuditLoggerError(Exception):
    """Raised when an audit logging operation fails."""


class AuditLogger:

    COLUMNS = [
        "audit_id",
        "timestamp",
        "transaction_id",
        "proposal_id",
        "item_code",
        "product_name",
        "update_type",
        "previous_value",
        "new_value",
        "approval_status",
        "execution_status",
        "reason",
    ]

    def __init__(self):

        self.records = []
        self._audit_counter = 0

    @staticmethod
    def _clean_text(value):

        if value is None:
            return None

        return str(value).strip()

    def log_event(
        self,
        event_type,
        transaction_id=None,
        proposal_id=None,
        item_code=None,
        product_name=None,
        update_type=None,
        previous_value=None,
        new_value=None,
        approval_status=None,
        execution_status=None,
        reason=None,
    ):

        """
        Record one audit event.

        event_type examples:
        PROPOSAL_CREATED
        APPROVED
        REJECTED
        UPDATE_APPLIED
        UPDATE_FAILED
        UPDATE_SKIPPED
        """

        if not isinstance(event_type, str) or not event_type.strip():
            raise AuditLoggerError(
                "event_type must be a non-empty string."
            )

        if update_type is not None:
            update_type = str(update_type).strip().upper()

            if update_type not in {"PRICE", "STOCK"}:
                raise AuditLoggerError(
                    "update_type must be PRICE or STOCK."
                )

        self._audit_counter += 1

        record = {
            "audit_id": f"AUDIT-{self._audit_counter:06d}",
            "timestamp": datetime.now(
                timezone.utc
            ).isoformat(),
            "event_type": event_type.strip().upper(),
            "transaction_id": self._clean_text(transaction_id),
            "proposal_id": self._clean_text(proposal_id),
            "item_code": self._clean_text(item_code),
            "product_name": self._clean_text(product_name),
            "update_type": update_type,
            "previous_value": previous_value,
            "new_value": new_value,
            "approval_status": self._clean_text(approval_status),
            "execution_status": self._clean_text(execution_status),
            "reason": self._clean_text(reason),
        }

        self.records.append(record)

        return record.copy()

    def log_proposal(
        self,
        proposal,
        transaction_id=None,
        product_name=None,
    ):

        if not isinstance(proposal, dict):
            raise AuditLoggerError(
                "Proposal must be a dictionary."
            )

        update_type = str(
            proposal.get("update_type", "")
        ).strip().upper()

        if update_type == "PRICE":
            previous_value = {
                "sale_price": proposal.get("current_sale_price"),
                "mrp": proposal.get("current_mrp"),
            }

            new_value = {
                "sale_price": proposal.get("new_sale_price"),
                "mrp": proposal.get("new_mrp"),
            }

        elif update_type == "STOCK":
            previous_value = proposal.get("current_stock")

            new_value = proposal.get("proposed_stock")

        else:
            raise AuditLoggerError(
                f"Unsupported proposal type: {update_type}"
            )

        return self.log_event(
            event_type="PROPOSAL_CREATED",
            transaction_id=transaction_id,
            proposal_id=proposal.get("proposal_id"),
            item_code=proposal.get("item_code"),
            product_name=product_name,
            update_type=update_type,
            previous_value=previous_value,
            new_value=new_value,
            approval_status=proposal.get(
                "approval_status",
                "PENDING",
            ),
            execution_status="PENDING",
            reason=proposal.get("reason"),
        )

    def log_result(
        self,
        proposal,
        result,
        transaction_id=None,
        product_name=None,
    ):

        if not isinstance(proposal, dict):
            raise AuditLoggerError(
                "Proposal must be a dictionary."
            )

        if not isinstance(result, dict):
            raise AuditLoggerError(
                "Result must be a dictionary."
            )

        status = str(
            result.get("status", "")
        ).strip().upper()

        event_mapping = {
            "APPLIED": "UPDATE_APPLIED",
            "SKIPPED": "UPDATE_SKIPPED",
            "REJECTED": "UPDATE_REJECTED",
            "FAILED": "UPDATE_FAILED",
        }

        if status not in event_mapping:
            raise AuditLoggerError(
                f"Unsupported execution status: {status}"
            )

        update_type = str(
            proposal.get("update_type", "")
        ).strip().upper()

        if update_type == "PRICE":
            previous_value = {
                "sale_price": proposal.get("current_sale_price"),
                "mrp": proposal.get("current_mrp"),
            }

            new_value = {
                "sale_price": proposal.get("new_sale_price"),
                "mrp": proposal.get("new_mrp"),
            }

        elif update_type == "STOCK":
            previous_value = proposal.get("current_stock")

            new_value = proposal.get("proposed_stock")

        else:
            raise AuditLoggerError(
                f"Unsupported proposal type: {update_type}"
            )

        return self.log_event(
            event_type=event_mapping[status],
            transaction_id=transaction_id,
            proposal_id=proposal.get("proposal_id"),
            item_code=proposal.get("item_code"),
            product_name=product_name,
            update_type=update_type,
            previous_value=previous_value,
            new_value=new_value,
            approval_status=proposal.get(
                "approval_status",
                "PENDING",
            ),
            execution_status=status,
            reason=result.get("reason"),
        )

    def get_records(self):

        """Return a DataFrame containing audit history."""

        return pd.DataFrame(
            self.records,
            columns=self.COLUMNS + ["event_type"],
        )

    def filter_records(
        self,
        transaction_id=None,
        item_code=None,
        execution_status=None,
        event_type=None,
    ):

        """Filter audit history without changing stored records."""

        records = self.get_records()

        if transaction_id is not None:
            records = records[
                records["transaction_id"]
                == str(transaction_id)
            ]

        if item_code is not None:
            records = records[
                records["item_code"]
                == str(item_code)
            ]

        if execution_status is not None:
            records = records[
                records["execution_status"]
                == str(execution_status).upper()
            ]

        if event_type is not None:
            records = records[
                records["event_type"]
                == str(event_type).upper()
            ]

        return records.reset_index(drop=True)

    def export_to_excel(
        self,
        output_path="output/update_audit.xlsx",
    ):

        """
        Export audit records to an Excel file.

        This writes only the audit report, never the catalogue.
        """

        path = Path(output_path)

        try:
            path.parent.mkdir(
                parents=True,
                exist_ok=True,
            )

            records = self.get_records()

            records.to_excel(
                path,
                index=False,
                engine="openpyxl",
            )

        except Exception as exc:
            raise AuditLoggerError(
                f"Could not export audit history: {exc}"
            ) from exc

        return {
            "status": "EXPORTED",
            "file_path": str(path),
            "total_records": len(records),
        }

    def get_summary(self):

        records = self.get_records()

        summary = {
            "total_events": len(records),
            "proposals_created": 0,
            "updates_applied": 0,
            "updates_skipped": 0,
            "updates_rejected": 0,
            "updates_failed": 0,
        }

        event_counts = records["event_type"].value_counts()

        summary["proposals_created"] = int(
            event_counts.get("PROPOSAL_CREATED", 0)
        )

        summary["updates_applied"] = int(
            event_counts.get("UPDATE_APPLIED", 0)
        )

        summary["updates_skipped"] = int(
            event_counts.get("UPDATE_SKIPPED", 0)
        )

        summary["updates_rejected"] = int(
            event_counts.get("UPDATE_REJECTED", 0)
        )

        summary["updates_failed"] = int(
            event_counts.get("UPDATE_FAILED", 0)
        )

        return summary
