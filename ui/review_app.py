
"""
Intelligent Product Catalogue and Inventory Synchronization System
Module 14.4: Review Dashboard

Features:
1. Matching overview
2. Update proposal review
3. Manual approval and rejection
4. Unmatched product report
5. Variant review
6. Unit mismatch review
7. Fuzzy matching candidates
8. Approved Excel export
9. Audit and execution summary

Safety:
- Dry-run is the default.
- No automatic approvals.
- Original Excel files are never overwritten.
- Actual updates require explicit approval and confirmation.
- Catalogue, audit, and execution summary outputs are separate files.
"""

import sys
from datetime import datetime
from pathlib import Path

import pandas as pd
import streamlit as st


# -------------------------------------------------
# Project path configuration
# -------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


from src.updates.real_excel_integration import (
    RealExcelIntegration,
)

from src.services.approval_service import (
    ApprovalServiceError,
)


# -------------------------------------------------
# Page configuration
# -------------------------------------------------

st.set_page_config(
    page_title="Product Catalogue Review Dashboard",
    page_icon="📦",
    layout="wide",
)

st.title("📦 Product Catalogue Review Dashboard")

st.caption(
    "Review product matches, inspect update proposals, "
    "and manually approve catalogue changes."
)


# -------------------------------------------------
# Session state initialization
# -------------------------------------------------

DEFAULT_SESSION_STATE = {
    "workflow": None,
    "current_proposals": None,
    "export_result": None,
    "selected_proposal_ids": [],
    "confirm_approved_export": False,
}

for key, default_value in DEFAULT_SESSION_STATE.items():

    if key not in st.session_state:
        st.session_state[key] = default_value


# -------------------------------------------------
# Integration initialization
# -------------------------------------------------

@st.cache_resource
def get_integration():
    return RealExcelIntegration()


integration = get_integration()

approval_service = integration.approval_service


# -------------------------------------------------
# Helper functions
# -------------------------------------------------

def get_workflow():
    """Return the current workflow result."""
    return st.session_state.workflow


def get_current_proposals():
    """Return the latest proposal DataFrame."""

    proposals = st.session_state.current_proposals

    if isinstance(proposals, pd.DataFrame):
        return proposals.copy(deep=True)

    workflow = get_workflow()

    if workflow is None:
        return None

    return workflow["proposals"].copy(deep=True)


def safe_dataframe(data):
    """Display a DataFrame only when it contains records."""

    if isinstance(data, pd.DataFrame) and not data.empty:

        st.dataframe(
            data,
            width="stretch",
            hide_index=True,
        )

    else:
        st.info("No records available.")


def show_metric(label, value):
    """Display a dashboard metric."""
    st.metric(label, value)


def reset_dashboard_state():
    """Reset dashboard workflow and approval state."""

    st.session_state.workflow = None
    st.session_state.current_proposals = None
    st.session_state.export_result = None

    st.session_state.selected_proposal_ids = []
    st.session_state.confirm_approved_export = False


def initialize_proposals(workflow):
    """Initialize proposal state from a new workflow."""

    st.session_state.current_proposals = (
        workflow["proposals"].copy(deep=True)
    )


def update_proposal_status(action, selected_ids):
    """
    Update approval status without losing previous decisions.

    Previously approved proposals remain approved when
    another proposal is rejected, and vice versa.
    """

    proposals = get_current_proposals()

    if proposals is None:
        raise ValueError("No proposals are available.")

    if action == "approve":

        updated = approval_service.approve_proposals(
            proposals,
            selected_ids,
        )

    elif action == "reject":

        updated = approval_service.reject_proposals(
            proposals,
            selected_ids,
        )

    else:
        raise ValueError(f"Unsupported proposal action: {action}")

    st.session_state.current_proposals = updated.copy(
        deep=True
    )

    st.session_state.export_result = None
    st.session_state.confirm_approved_export = False


def get_timestamp():
    """Return a unique timestamp for output filenames."""

    return datetime.now().strftime(
        "%Y%m%d_%H%M%S_%f"
    )


# -------------------------------------------------
# Sidebar
# -------------------------------------------------

st.sidebar.title("Dashboard Controls")

st.sidebar.info(
    """
    **Workflow mode: DRY RUN**

    Running the review workflow does not modify
    the original catalogue.

    Actual changes happen only after explicit
    approval and approved Excel export.
    """
)


if st.sidebar.button(
    "🔄 Run Product Review",
    width="stretch",
):

    try:

        with st.spinner(
            "Running product matching and validation..."
        ):

            workflow = integration.run()

            st.session_state.workflow = workflow

            initialize_proposals(workflow)

            st.session_state.export_result = None
            st.session_state.selected_proposal_ids = []
            st.session_state.confirm_approved_export = False

        st.sidebar.success(
            "Review workflow completed."
        )

        st.rerun()

    except Exception as exc:

        st.sidebar.error(
            f"Workflow failed: {exc}"
        )


if st.sidebar.button(
    "Clear Dashboard Session",
    width="stretch",
):

    reset_dashboard_state()

    st.rerun()


# -------------------------------------------------
# Dashboard content
# -------------------------------------------------

workflow = get_workflow()

if workflow is None:

    st.info(
        "Click **Run Product Review** in the sidebar "
        "to load catalogue and farmer extract data."
    )

    st.subheader("Dashboard Features")

    col1, col2, col3 = st.columns(3)

    with col1:

        st.markdown("### 🔍 Product Matching")

        st.write(
            "Inspect exact matches, unmatched products, "
            "ambiguous matches and variant reviews."
        )

    with col2:

        st.markdown("### ✅ Manual Approval")

        st.write(
            "Review proposed price and stock changes "
            "before approving or rejecting them."
        )

    with col3:

        st.markdown("### 📊 Reports")

        st.write(
            "Inspect execution summaries, validation "
            "results and audit history."
        )

    st.stop()


# -------------------------------------------------
# Current proposal data
# -------------------------------------------------

proposals = get_current_proposals()

if proposals is None:

    st.error(
        "Proposal data is unavailable. Run the review workflow again."
    )

    st.stop()


# -------------------------------------------------
# Matching summary
# -------------------------------------------------

matching_summary = workflow[
    "matching_results"
]["summary"]

proposal_summary = workflow[
    "proposal_summary"
]

st.header("1. Matching Overview")

col1, col2, col3, col4 = st.columns(4)

with col1:

    show_metric(
        "Farmer Products",
        matching_summary.get("total_farmer_products", 0),
    )

with col2:

    show_metric(
        "Exact Matches",
        matching_summary.get("exact_matches", 0),
    )

with col3:

    show_metric(
        "Variant Reviews",
        matching_summary.get("variant_reviews", 0),
    )

with col4:

    show_metric(
        "Unit Mismatches",
        matching_summary.get("unit_mismatches", 0),
    )


col5, col6, col7, col8 = st.columns(4)

with col5:

    show_metric(
        "Unmatched",
        matching_summary.get("unmatched_products", 0),
    )

with col6:

    show_metric(
        "Ambiguous",
        matching_summary.get("ambiguous_matches", 0),
    )

with col7:

    show_metric(
        "Invalid Inputs",
        matching_summary.get("invalid_inputs", 0),
    )

with col8:

    show_metric(
        "Fuzzy Candidates",
        matching_summary.get("fuzzy_candidates", 0),
    )


# -------------------------------------------------
# Proposal summary
# -------------------------------------------------

st.divider()

st.header("2. Update Proposal Summary")

col1, col2, col3, col4 = st.columns(4)

with col1:

    show_metric(
        "Total Proposals",
        len(proposals),
    )

with col2:

    show_metric(
        "Price Proposals",
        proposal_summary.get("price_proposals", 0),
    )

with col3:

    show_metric(
        "Stock Proposals",
        proposal_summary.get("stock_proposals", 0),
    )

with col4:

    show_metric(
        "Blocked",
        proposal_summary.get("blocked", 0),
    )


st.subheader("Generated Proposals")

safe_dataframe(proposals)


# -------------------------------------------------
# Product matching reports
# -------------------------------------------------

st.divider()

st.header("3. Product Matching Reports")

try:

    reports = integration.matching_report.generate_report(
        workflow["matching_results"]
    )

    tab1, tab2, tab3, tab4, tab5 = st.tabs(
        [
            "Exact Matches",
            "Fuzzy Candidates",
            "Unmatched Products",
            "Manual Review",
            "Matching Summary",
        ]
    )

    with tab1:

        st.subheader("Exact Product Matches")

        safe_dataframe(
            reports["exact_matches"]
        )

    with tab2:

        st.subheader("Fuzzy Matching Candidates")

        safe_dataframe(
            reports["fuzzy_candidates"]
        )

    with tab3:

        st.subheader("Unmatched Products")

        safe_dataframe(
            reports["unmatched_products"]
        )

    with tab4:

        st.subheader("Products Requiring Manual Review")

        safe_dataframe(
            reports["manual_review"]
        )

    with tab5:

        st.subheader("Matching Summary")

        safe_dataframe(
            reports["summary"]
        )

except Exception as exc:

    st.error(
        f"Could not generate matching reports: {exc}"
    )


# -------------------------------------------------
# Manual approval and rejection
# -------------------------------------------------

st.divider()

st.header("4. Manual Proposal Approval")

st.warning(
    "Review every proposal carefully. Approval in this dashboard "
    "does not itself modify the original Excel workbook."
)


if proposals.empty:

    st.info(
        "There are no proposals available for approval."
    )

else:

    try:

        reviewable = approval_service.get_reviewable_proposals(
            proposals
        )

        if reviewable.empty:

            st.info(
                "There are no pending proposals ready for review."
            )

        else:

            st.subheader("Pending Proposals")

            safe_dataframe(reviewable)

            available_ids = (
                reviewable["proposal_id"]
                .astype(str)
                .tolist()
            )

            selected_ids = st.multiselect(
                "Select proposal IDs to review",
                options=available_ids,
                key="selected_proposal_ids",
            )

            col1, col2 = st.columns(2)

            with col1:

                if st.button(
                    "✅ Approve Selected",
                    disabled=not selected_ids,
                    width="stretch",
                ):

                    try:

                        update_proposal_status(
                            action="approve",
                            selected_ids=selected_ids,
                        )

                        st.success(
                            f"{len(selected_ids)} proposal(s) "
                            "marked APPROVED."
                        )

                        st.rerun()

                    except ApprovalServiceError as exc:

                        st.error(str(exc))

                    except Exception as exc:

                        st.error(
                            f"Approval failed: {exc}"
                        )

            with col2:

                if st.button(
                    "❌ Reject Selected",
                    disabled=not selected_ids,
                    width="stretch",
                ):

                    try:

                        update_proposal_status(
                            action="reject",
                            selected_ids=selected_ids,
                        )

                        st.warning(
                            f"{len(selected_ids)} proposal(s) "
                            "marked REJECTED."
                        )

                        st.rerun()

                    except ApprovalServiceError as exc:

                        st.error(str(exc))

                    except Exception as exc:

                        st.error(
                            f"Rejection failed: {exc}"
                        )

    except ApprovalServiceError as exc:

        st.error(
            f"Approval validation failed: {exc}"
        )


# -------------------------------------------------
# Approval status
# -------------------------------------------------

st.divider()

st.header("5. Approval Status")

current_proposals = get_current_proposals()

if current_proposals is not None and not current_proposals.empty:

    approval_summary = approval_service.get_summary(
        current_proposals
    )

    col1, col2, col3, col4 = st.columns(4)

    with col1:

        show_metric(
            "Pending",
            approval_summary["pending"],
        )

    with col2:

        show_metric(
            "Approved",
            approval_summary["approved"],
        )

    with col3:

        show_metric(
            "Rejected",
            approval_summary["rejected"],
        )

    with col4:

        show_metric(
            "Blocked",
            approval_summary["blocked"],
        )

    st.subheader("Current Approval Records")

    safe_dataframe(current_proposals)

else:

    st.info(
        "No approval records available."
    )


# -------------------------------------------------
# Approved Excel export
# -------------------------------------------------

st.divider()

st.header("6. Approved Catalogue Export")

st.write(
    """
    This operation executes explicitly approved proposals,
    exports a separate catalogue workbook, validates the export,
    and generates an audit report and consolidated execution summary.
    """
)


if current_proposals is not None and not current_proposals.empty:

    approved_ids = (
        approval_service.get_approved_proposal_ids(
            current_proposals
        )
    )

    if approved_ids:

        st.success(
            f"{len(approved_ids)} proposal(s) are approved "
            "and eligible for export."
        )

        st.write(
            "Approved proposal IDs:",
            approved_ids,
        )

        confirmation = st.checkbox(
            "I have reviewed these proposals and confirm "
            "that the approved changes may be exported.",
            key="confirm_approved_export",
        )

        if st.button(
            "🚀 Execute Approved Export",
            disabled=not confirmation,
            width="stretch",
        ):

            timestamp = get_timestamp()

            output_dir = PROJECT_ROOT / "output"

            output_dir.mkdir(
                parents=True,
                exist_ok=True,
            )

            catalogue_path = (
                output_dir
                / f"dashboard_catalogue_{timestamp}.xlsx"
            )

            audit_path = (
                output_dir
                / f"dashboard_audit_{timestamp}.xlsx"
            )

            execution_summary_path = (
                output_dir
                / f"dashboard_execution_summary_{timestamp}.xlsx"
            )

            try:

                with st.spinner(
                    "Executing approved updates, validating Excel export "
                    "and generating reports..."
                ):

                    export_result = (
                        integration.run_approved_export(
                            approved_proposal_ids=approved_ids,
                            output_path=str(catalogue_path),
                            audit_output_path=str(audit_path),
                            execution_summary_output_path=str(
                                execution_summary_path
                            ),
                        )
                    )

                    st.session_state.export_result = (
                        export_result
                    )

                st.success(
                    "Approved catalogue export completed successfully."
                )

                st.rerun()

            except Exception as exc:

                st.error(
                    f"Approved export failed: {exc}"
                )

    else:

        st.info(
            "No approved proposals available. "
            "Approve a proposal before exporting."
        )

else:

    st.info(
        "No proposals available for export."
    )


# -------------------------------------------------
# Export result
# -------------------------------------------------

if st.session_state.export_result is not None:

    result = st.session_state.export_result

    st.divider()

    st.header("7. Export Results")

    st.success(
        "Export workflow completed successfully."
    )

    st.subheader("Generated Output Files")

    st.write(
        "**Updated catalogue:**",
        result["catalogue_output"],
    )

    st.write(
        "**Audit report:**",
        result["audit_output"],
    )

    st.write(
        "**Execution summary:**",
        result["execution_summary_output"],
    )

    st.write(
        "**Approved proposal IDs:**",
        result["approved_proposal_ids"],
    )

    # ---------------------------------------------
    # Export validation
    # ---------------------------------------------

    st.subheader("Export Validation")

    validation = result["validation_result"]

    st.write(
        "Status:",
        validation["status"],
    )

    st.write(
        "Issues:",
        validation["issue_count"],
    )

    # ---------------------------------------------
    # Audit summary
    # ---------------------------------------------

    st.subheader("Audit Summary")

    st.json(
        result["audit_summary"]
    )

    st.subheader("Audit Export")

    st.json(
        result["audit_export_result"]
    )

    # ---------------------------------------------
    # Consolidated execution summary
    # ---------------------------------------------

    st.subheader("Consolidated Execution Summary")

    st.json(
        result["execution_summary"]
    )

    st.subheader("Execution Summary Export")

    st.json(
        result["execution_summary_export"]
    )

    # ---------------------------------------------
    # Original file integrity
    # ---------------------------------------------

    st.subheader("Original File Integrity")

    integrity_data = {
        "Catalogue file unchanged": (
            result["catalogue_file_unchanged"]
        ),
        "Farmer file unchanged": (
            result["farmer_file_unchanged"]
        ),
    }

    st.json(integrity_data)


# -------------------------------------------------
# Footer
# -------------------------------------------------

st.divider()

st.caption(
    "Intelligent Product Catalogue and Inventory "
    "Synchronization System | Module 14.4"
)

st.caption(
    "Safety: Original input files are preserved. "
    "Only explicitly approved proposals can be exported."
)
