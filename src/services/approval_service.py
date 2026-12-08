
from typing import Iterable

import pandas as pd


class ApprovalServiceError(Exception):
    """Raised when proposal approval operations fail."""


class ApprovalService:
    """
    Manages manual approval and rejection of catalogue update proposals.

    Only proposals with validation_status == READY_FOR_REVIEW
    can be approved.

    No proposal is approved automatically.
    """

    REQUIRED_COLUMNS = {
        "proposal_id",
        "proposal_type",
        "item_code",
        "product_name",
        "old_value",
        "new_value",
        "validation_status",
        "approval_status",
        "message",
    }

    def _validate_proposals(self, proposals: pd.DataFrame) -> None:
        if not isinstance(proposals, pd.DataFrame):
            raise ApprovalServiceError(
                "Proposals must be a pandas DataFrame."
            )

        if proposals.empty:
            raise ApprovalServiceError(
                "No proposals were provided."
            )

        missing = self.REQUIRED_COLUMNS - set(proposals.columns)

        if missing:
            raise ApprovalServiceError(
                f"Missing proposal columns: {sorted(missing)}"
            )

        if proposals["proposal_id"].isna().any():
            raise ApprovalServiceError(
                "Proposal IDs cannot be empty."
            )

        if proposals["proposal_id"].duplicated().any():
            raise ApprovalServiceError(
                "Duplicate proposal IDs detected."
            )

    def get_reviewable_proposals(
        self,
        proposals: pd.DataFrame,
    ) -> pd.DataFrame:
        """
        Return proposals eligible for manual review.

        The original DataFrame is not modified.
        """
        self._validate_proposals(proposals)

        reviewable = proposals[
            (proposals["validation_status"] == "READY_FOR_REVIEW")
            & (proposals["approval_status"] == "PENDING")
        ].copy()

        return reviewable.reset_index(drop=True)

    def approve_proposals(
        self,
        proposals: pd.DataFrame,
        approved_proposal_ids: Iterable[str],
    ) -> pd.DataFrame:
        """
        Approve only explicitly selected, valid proposal IDs.

        Returns a new DataFrame. The original is unchanged.
        """
        self._validate_proposals(proposals)

        if isinstance(approved_proposal_ids, str):
            raise ApprovalServiceError(
                "Provide proposal IDs as a collection, not a string."
            )

        try:
            selected_ids = list(approved_proposal_ids)
        except TypeError as exc:
            raise ApprovalServiceError(
                "Approved proposal IDs must be iterable."
            ) from exc

        if len(selected_ids) != len(set(selected_ids)):
            raise ApprovalServiceError(
                "Duplicate IDs were supplied for approval."
            )

        if any(
            not isinstance(proposal_id, str) or not proposal_id.strip()
            for proposal_id in selected_ids
        ):
            raise ApprovalServiceError(
                "Every approved proposal ID must be a nonempty string."
            )

        result = proposals.copy(deep=True)

        available_ids = set(result["proposal_id"].astype(str))

        unknown_ids = set(selected_ids) - available_ids

        if unknown_ids:
            raise ApprovalServiceError(
                f"Unknown proposal IDs: {sorted(unknown_ids)}"
            )

        for proposal_id in selected_ids:
            row = result[
                result["proposal_id"].astype(str) == proposal_id
            ].iloc[0]

            if row["validation_status"] != "READY_FOR_REVIEW":
                raise ApprovalServiceError(
                    f"Proposal {proposal_id} is not valid for approval."
                )

            if row["approval_status"] != "PENDING":
                raise ApprovalServiceError(
                    f"Proposal {proposal_id} is not pending approval."
                )

        if selected_ids:
            mask = result["proposal_id"].astype(str).isin(selected_ids)
            result.loc[mask, "approval_status"] = "APPROVED"

        return result

    def reject_proposals(
        self,
        proposals: pd.DataFrame,
        rejected_proposal_ids: Iterable[str],
    ) -> pd.DataFrame:
        """
        Mark explicitly selected pending proposals as REJECTED.
        """
        self._validate_proposals(proposals)

        if isinstance(rejected_proposal_ids, str):
            raise ApprovalServiceError(
                "Provide proposal IDs as a collection, not a string."
            )

        try:
            selected_ids = list(rejected_proposal_ids)
        except TypeError as exc:
            raise ApprovalServiceError(
                "Rejected proposal IDs must be iterable."
            ) from exc

        if len(selected_ids) != len(set(selected_ids)):
            raise ApprovalServiceError(
                "Duplicate IDs were supplied for rejection."
            )

        if any(
            not isinstance(proposal_id, str) or not proposal_id.strip()
            for proposal_id in selected_ids
        ):
            raise ApprovalServiceError(
                "Every rejected proposal ID must be a nonempty string."
            )

        result = proposals.copy(deep=True)

        available_ids = set(result["proposal_id"].astype(str))
        unknown_ids = set(selected_ids) - available_ids

        if unknown_ids:
            raise ApprovalServiceError(
                f"Unknown proposal IDs: {sorted(unknown_ids)}"
            )

        for proposal_id in selected_ids:
            row = result[
                result["proposal_id"].astype(str) == proposal_id
            ].iloc[0]

            if row["approval_status"] != "PENDING":
                raise ApprovalServiceError(
                    f"Proposal {proposal_id} is not pending approval."
                )

        if selected_ids:
            mask = result["proposal_id"].astype(str).isin(selected_ids)
            result.loc[mask, "approval_status"] = "REJECTED"

        return result

    def get_approved_proposal_ids(
        self,
        proposals: pd.DataFrame,
    ) -> list[str]:
        """Return IDs of proposals explicitly marked APPROVED."""
        self._validate_proposals(proposals)

        approved = proposals[
            (proposals["validation_status"] == "READY_FOR_REVIEW")
            & (proposals["approval_status"] == "APPROVED")
        ]

        return approved["proposal_id"].astype(str).tolist()

    def get_summary(
        self,
        proposals: pd.DataFrame,
    ) -> dict:
        """Return a summary of proposal approval statuses."""
        self._validate_proposals(proposals)

        return {
            "total_proposals": len(proposals),
            "ready_for_review": int(
                (proposals["validation_status"] == "READY_FOR_REVIEW").sum()
            ),
            "blocked": int(
                (proposals["validation_status"] == "BLOCKED").sum()
            ),
            "pending": int(
                (proposals["approval_status"] == "PENDING").sum()
            ),
            "approved": int(
                (proposals["approval_status"] == "APPROVED").sum()
            ),
            "rejected": int(
                (proposals["approval_status"] == "REJECTED").sum()
            ),
        }
