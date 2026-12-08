"""
Consolidated Execution Summary

Builds a structured summary from the Real Excel Integration workflow.

Includes:
1. Excel ingestion
2. Data preprocessing
3. Product matching
4. Update proposal generation
5. Update engine execution
6. Approval information
7. Audit information
8. Original file integrity
9. Final workflow status

This module only reports workflow results.
It does not approve or apply updates.
"""

from pathlib import Path

import pandas as pd


class ExecutionSummaryError(Exception):
    """Raised when an execution summary cannot be generated."""


class ExecutionSummary:

    SUMMARY_COLUMNS = [
        "section",
        "metric",
        "value",
    ]

    REQUIRED_WORKFLOW_KEYS = [
        "catalogue_raw",
        "farmer_raw",
        "catalogue_clean",
        "farmer_clean",
        "matching_results",
        "proposals",
        "proposal_summary",
        "update_result",
    ]

    # -------------------------------------------------
    # Validation
    # -------------------------------------------------

    @staticmethod
    def _validate_workflow(workflow):

        if not isinstance(workflow, dict):
            raise ExecutionSummaryError(
                "Workflow result must be a dictionary."
            )

        missing_keys = [
            key
            for key in ExecutionSummary.REQUIRED_WORKFLOW_KEYS
            if key not in workflow
        ]

        if missing_keys:
            raise ExecutionSummaryError(
                f"Workflow result is missing required keys: {missing_keys}"
            )

        if not isinstance(workflow["matching_results"], dict):
            raise ExecutionSummaryError(
                "matching_results must be a dictionary."
            )

        if not isinstance(workflow["proposal_summary"], dict):
            raise ExecutionSummaryError(
                "proposal_summary must be a dictionary."
            )

        if not isinstance(workflow["proposals"], pd.DataFrame):
            raise ExecutionSummaryError(
                "proposals must be a pandas DataFrame."
            )

        update_result = workflow["update_result"]

        if update_result is not None and not isinstance(
            update_result,
            dict,
        ):
            raise ExecutionSummaryError(
                "update_result must be a dictionary or None."
            )

    # -------------------------------------------------
    # Execution statistics
    # -------------------------------------------------

    @staticmethod
    def _get_execution_statistics(update_result):

        statuses = []

        if update_result is not None:

            execution_results = update_result.get(
                "execution_results",
                [],
            )

            if not isinstance(execution_results, list):
                raise ExecutionSummaryError(
                    "execution_results must be a list."
                )

            statuses = [
                str(result.get("status", "UNKNOWN")).upper()
                for result in execution_results
                if isinstance(result, dict)
            ]

        status_counts = {}

        for status in statuses:
            status_counts[status] = (
                status_counts.get(status, 0) + 1
            )

        return {
            "total_execution_records": len(statuses),
            "applied": status_counts.get("APPLIED", 0),
            "skipped": status_counts.get("SKIPPED", 0),
            "rejected": status_counts.get("REJECTED", 0),
            "failed": status_counts.get("FAILED", 0),
            "status_counts": status_counts,
        }

    # -------------------------------------------------
    # Integrity statistics
    # -------------------------------------------------

    @staticmethod
    def _get_integrity_statistics(workflow):

        catalogue_unchanged = workflow.get(
            "catalogue_file_unchanged",
            False,
        )

        farmer_unchanged = workflow.get(
            "farmer_file_unchanged",
            False,
        )

        return {
            "catalogue_file_unchanged": bool(
                catalogue_unchanged
            ),
            "farmer_file_unchanged": bool(
                farmer_unchanged
            ),
            "original_catalogue_unchanged": (
                workflow.get("update_result") is None
                or bool(
                    workflow["update_result"].get(
                        "original_catalogue_unchanged",
                        False,
                    )
                )
            ),
        }

    # -------------------------------------------------
    # Build consolidated summary
    # -------------------------------------------------

    def build_summary(
        self,
        workflow,
        workflow_type="DRY_RUN",
        approval_summary=None,
        export_result=None,
        validation_result=None,
        audit_summary=None,
    ):

        self._validate_workflow(workflow)

        workflow_type = str(workflow_type).upper()

        if workflow_type not in {
            "DRY_RUN",
            "APPROVED_EXPORT",
        }:
            raise ExecutionSummaryError(
                f"Unsupported workflow type: {workflow_type}"
            )

        catalogue_raw = workflow["catalogue_raw"]
        farmer_raw = workflow["farmer_raw"]
        catalogue_clean = workflow["catalogue_clean"]
        farmer_clean = workflow["farmer_clean"]

        matching_results = workflow["matching_results"]
        proposals = workflow["proposals"]
        proposal_summary = workflow["proposal_summary"]
        update_result = workflow["update_result"]

        matching_summary = matching_results.get(
            "summary",
            {},
        )

        if not isinstance(matching_summary, dict):
            raise ExecutionSummaryError(
                "Matching summary must be a dictionary."
            )

        execution_statistics = (
            self._get_execution_statistics(update_result)
        )

        integrity_statistics = (
            self._get_integrity_statistics(workflow)
        )

        integrity_passed = all(
            integrity_statistics.values()
        )

        # A dry run must never apply an update.
        if (
            workflow_type == "DRY_RUN"
            and execution_statistics["applied"] > 0
        ):
            raise ExecutionSummaryError(
                "Dry-run summary cannot contain applied updates."
            )

        # -------------------------------------------------
        # Final workflow status
        # -------------------------------------------------

        final_status = (
            "SUCCESS"
            if integrity_passed
            else "FAILED"
        )

        # -------------------------------------------------
        # Consolidated result
        # -------------------------------------------------

        summary = {
            "workflow_type": workflow_type,
            "workflow_status": final_status,

            "ingestion": {
                "catalogue_rows": len(catalogue_raw),
                "farmer_rows": len(farmer_raw),
            },

            "preprocessing": {
                "clean_catalogue_rows": len(catalogue_clean),
                "clean_farmer_rows": len(farmer_clean),
            },

            "matching": dict(matching_summary),

            "proposals": {
                **proposal_summary,
                "proposal_dataframe_rows": len(proposals),
            },

            "execution": {
                "transaction_id": (
                    update_result.get("transaction_id")
                    if update_result is not None
                    else None
                ),
                **execution_statistics,
            },

            "approval": (
                dict(approval_summary)
                if approval_summary is not None
                else {
                    "status": "NOT_PERFORMED"
                }
            ),

            "export": (
                dict(export_result)
                if export_result is not None
                else {
                    "status": "NOT_PERFORMED"
                }
            ),

            "export_validation": (
                dict(validation_result)
                if validation_result is not None
                else {
                    "status": "NOT_PERFORMED"
                }
            ),

            "audit": (
                dict(audit_summary)
                if audit_summary is not None
                else (
                    dict(update_result.get("audit_summary", {}))
                    if update_result is not None
                    else {}
                )
            ),

            "integrity": integrity_statistics,
        }

        return summary

    # -------------------------------------------------
    # Convert summary to DataFrame
    # -------------------------------------------------

    def to_dataframe(self, summary):

        if not isinstance(summary, dict):
            raise ExecutionSummaryError(
                "Summary must be a dictionary."
            )

        rows = []

        def add_section(section_name, section_data):

            if not isinstance(section_data, dict):
                return

            for metric, value in section_data.items():

                if isinstance(value, dict):
                    value = str(value)

                elif isinstance(value, list):
                    value = str(value)

                rows.append({
                    "section": section_name,
                    "metric": metric,
                    "value": value,
                })

        rows.append({
            "section": "workflow",
            "metric": "workflow_type",
            "value": summary.get("workflow_type"),
        })

        rows.append({
            "section": "workflow",
            "metric": "workflow_status",
            "value": summary.get("workflow_status"),
        })

        for section_name in [
            "ingestion",
            "preprocessing",
            "matching",
            "proposals",
            "execution",
            "approval",
            "export",
            "export_validation",
            "audit",
            "integrity",
        ]:
            add_section(
                section_name,
                summary.get(section_name, {}),
            )

        return pd.DataFrame(
            rows,
            columns=self.SUMMARY_COLUMNS,
        )

    # -------------------------------------------------
    # Export consolidated summary
    # -------------------------------------------------

    def export_summary(
        self,
        summary,
        output_path="output/execution_summary.xlsx",
    ):

        output_path = Path(output_path)

        if output_path.suffix.lower() != ".xlsx":
            raise ExecutionSummaryError(
                "Execution summary must be exported as .xlsx."
            )

        if output_path.exists():
            raise ExecutionSummaryError(
                f"Output file already exists: {output_path}"
            )

        dataframe = self.to_dataframe(summary)

        output_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        try:

            with pd.ExcelWriter(
                output_path,
                engine="openpyxl",
            ) as writer:

                dataframe.to_excel(
                    writer,
                    sheet_name="Execution Summary",
                    index=False,
                )

        except Exception as exc:

            if output_path.exists():
                output_path.unlink()

            raise ExecutionSummaryError(
                f"Could not export execution summary: {exc}"
            ) from exc

        return {
            "status": "SUCCESS",
            "output_file": str(output_path),
            "total_rows": len(dataframe),
            "total_sheets": 1,
        }
"""
Consolidated Execution Summary

Builds a structured summary from the Real Excel Integration workflow.

Includes:
1. Excel ingestion
2. Data preprocessing
3. Product matching
4. Update proposal generation
5. Update engine execution
6. Approval information
7. Audit information
8. Original file integrity
9. Final workflow status

This module only reports workflow results.
It does not approve or apply updates.
"""

import os
import tempfile
from pathlib import Path

import pandas as pd
from openpyxl import load_workbook


class ExecutionSummaryError(Exception):
    """Raised when an execution summary cannot be generated."""


class ExecutionSummary:

    SUMMARY_COLUMNS = [
        "section",
        "metric",
        "value",
    ]

    REQUIRED_WORKFLOW_KEYS = [
        "catalogue_raw",
        "farmer_raw",
        "catalogue_clean",
        "farmer_clean",
        "matching_results",
        "proposals",
        "proposal_summary",
        "update_result",
    ]

    # -------------------------------------------------
    # Validation
    # -------------------------------------------------

    @staticmethod
    def _validate_workflow(workflow):

        if not isinstance(workflow, dict):
            raise ExecutionSummaryError(
                "Workflow result must be a dictionary."
            )

        missing_keys = [
            key
            for key in ExecutionSummary.REQUIRED_WORKFLOW_KEYS
            if key not in workflow
        ]

        if missing_keys:
            raise ExecutionSummaryError(
                f"Workflow result is missing required keys: {missing_keys}"
            )

        if not isinstance(workflow["matching_results"], dict):
            raise ExecutionSummaryError(
                "matching_results must be a dictionary."
            )

        if not isinstance(workflow["proposal_summary"], dict):
            raise ExecutionSummaryError(
                "proposal_summary must be a dictionary."
            )

        if not isinstance(workflow["proposals"], pd.DataFrame):
            raise ExecutionSummaryError(
                "proposals must be a pandas DataFrame."
            )

        update_result = workflow["update_result"]

        if update_result is not None and not isinstance(
            update_result,
            dict,
        ):
            raise ExecutionSummaryError(
                "update_result must be a dictionary or None."
            )

    # -------------------------------------------------
    # Execution statistics
    # -------------------------------------------------

    @staticmethod
    def _get_execution_statistics(update_result):

        statuses = []

        if update_result is not None:

            execution_results = update_result.get(
                "execution_results",
                [],
            )

            if not isinstance(execution_results, list):
                raise ExecutionSummaryError(
                    "execution_results must be a list."
                )

            statuses = [
                str(result.get("status", "UNKNOWN")).upper()
                for result in execution_results
                if isinstance(result, dict)
            ]

        status_counts = {}

        for status in statuses:
            status_counts[status] = (
                status_counts.get(status, 0) + 1
            )

        return {
            "total_execution_records": len(statuses),
            "applied": status_counts.get("APPLIED", 0),
            "skipped": status_counts.get("SKIPPED", 0),
            "rejected": status_counts.get("REJECTED", 0),
            "failed": status_counts.get("FAILED", 0),
            "status_counts": status_counts,
        }

    # -------------------------------------------------
    # Integrity statistics
    # -------------------------------------------------

    @staticmethod
    def _get_integrity_statistics(workflow):

        catalogue_unchanged = workflow.get(
            "catalogue_file_unchanged",
            False,
        )

        farmer_unchanged = workflow.get(
            "farmer_file_unchanged",
            False,
        )

        return {
            "catalogue_file_unchanged": bool(
                catalogue_unchanged
            ),
            "farmer_file_unchanged": bool(
                farmer_unchanged
            ),
            "original_catalogue_unchanged": (
                workflow.get("update_result") is None
                or bool(
                    workflow["update_result"].get(
                        "original_catalogue_unchanged",
                        False,
                    )
                )
            ),
        }

    # -------------------------------------------------
    # Build consolidated summary
    # -------------------------------------------------

    def build_summary(
        self,
        workflow,
        workflow_type="DRY_RUN",
        approval_summary=None,
        export_result=None,
        validation_result=None,
        audit_summary=None,
    ):

        self._validate_workflow(workflow)

        workflow_type = str(workflow_type).upper()

        if workflow_type not in {
            "DRY_RUN",
            "APPROVED_EXPORT",
        }:
            raise ExecutionSummaryError(
                f"Unsupported workflow type: {workflow_type}"
            )

        catalogue_raw = workflow["catalogue_raw"]
        farmer_raw = workflow["farmer_raw"]
        catalogue_clean = workflow["catalogue_clean"]
        farmer_clean = workflow["farmer_clean"]

        matching_results = workflow["matching_results"]
        proposals = workflow["proposals"]
        proposal_summary = workflow["proposal_summary"]
        update_result = workflow["update_result"]

        matching_summary = matching_results.get(
            "summary",
            {},
        )

        if not isinstance(matching_summary, dict):
            raise ExecutionSummaryError(
                "Matching summary must be a dictionary."
            )

        execution_statistics = (
            self._get_execution_statistics(update_result)
        )

        integrity_statistics = (
            self._get_integrity_statistics(workflow)
        )

        integrity_passed = all(
            integrity_statistics.values()
        )

        # A dry run must never apply an update.
        if (
            workflow_type == "DRY_RUN"
            and execution_statistics["applied"] > 0
        ):
            raise ExecutionSummaryError(
                "Dry-run summary cannot contain applied updates."
            )

        # -------------------------------------------------
        # Final workflow status
        # -------------------------------------------------

        final_status = (
            "SUCCESS"
            if integrity_passed
            else "FAILED"
        )

        # -------------------------------------------------
        # Consolidated result
        # -------------------------------------------------

        summary = {
            "workflow_type": workflow_type,
            "workflow_status": final_status,

            "ingestion": {
                "catalogue_rows": len(catalogue_raw),
                "farmer_rows": len(farmer_raw),
            },

            "preprocessing": {
                "clean_catalogue_rows": len(catalogue_clean),
                "clean_farmer_rows": len(farmer_clean),
            },

            "matching": dict(matching_summary),

            "proposals": {
                **proposal_summary,
                "proposal_dataframe_rows": len(proposals),
            },

            "execution": {
                "transaction_id": (
                    update_result.get("transaction_id")
                    if update_result is not None
                    else None
                ),
                **execution_statistics,
            },

            "approval": (
                dict(approval_summary)
                if approval_summary is not None
                else {
                    "status": "NOT_PERFORMED"
                }
            ),

            "export": (
                dict(export_result)
                if export_result is not None
                else {
                    "status": "NOT_PERFORMED"
                }
            ),

            "export_validation": (
                dict(validation_result)
                if validation_result is not None
                else {
                    "status": "NOT_PERFORMED"
                }
            ),

            "audit": (
                dict(audit_summary)
                if audit_summary is not None
                else (
                    dict(update_result.get("audit_summary", {}))
                    if update_result is not None
                    else {}
                )
            ),

            "integrity": integrity_statistics,
        }

        return summary

    # -------------------------------------------------
    # Convert summary to DataFrame
    # -------------------------------------------------

    def to_dataframe(self, summary):

        if not isinstance(summary, dict):
            raise ExecutionSummaryError(
                "Summary must be a dictionary."
            )

        rows = []

        def add_section(section_name, section_data):

            if not isinstance(section_data, dict):
                return

            for metric, value in section_data.items():

                if isinstance(value, dict):
                    value = str(value)

                elif isinstance(value, list):
                    value = str(value)

                rows.append({
                    "section": section_name,
                    "metric": metric,
                    "value": value,
                })

        rows.append({
            "section": "workflow",
            "metric": "workflow_type",
            "value": summary.get("workflow_type"),
        })

        rows.append({
            "section": "workflow",
            "metric": "workflow_status",
            "value": summary.get("workflow_status"),
        })

        for section_name in [
            "ingestion",
            "preprocessing",
            "matching",
            "proposals",
            "execution",
            "approval",
            "export",
            "export_validation",
            "audit",
            "integrity",
        ]:
            add_section(
                section_name,
                summary.get(section_name, {}),
            )

        return pd.DataFrame(
            rows,
            columns=self.SUMMARY_COLUMNS,
        )

    # -------------------------------------------------
    # Atomic publication
    # -------------------------------------------------

    @staticmethod
    def _publish_without_overwrite(temporary_path, output_path):
        """
        Atomically publish a completed summary without
        replacing an existing destination.
        """
        try:
            os.link(temporary_path, output_path)

        except FileExistsError as exc:
            raise ExecutionSummaryError(
                f"Output file already exists: {output_path}"
            ) from exc

        except OSError as exc:
            raise ExecutionSummaryError(
                f"Could not safely publish execution summary: {exc}"
            ) from exc

        try:
            temporary_path.unlink()
        except OSError:
            # The published file is already complete.
            pass

    # -------------------------------------------------
    # Export consolidated summary
    # -------------------------------------------------

    def export_summary(
        self,
        summary,
        output_path="output/execution_summary.xlsx",
    ):

        output_path = Path(output_path).resolve()

        if output_path.suffix.lower() != ".xlsx":
            raise ExecutionSummaryError(
                "Execution summary must be exported as .xlsx."
            )

        if output_path.exists():
            raise ExecutionSummaryError(
                f"Output file already exists: {output_path}"
            )

        dataframe = self.to_dataframe(summary)

        temporary_path = None

        try:
            output_path.parent.mkdir(
                parents=True,
                exist_ok=True,
            )

            file_descriptor, temporary_name = tempfile.mkstemp(
                suffix=".xlsx",
                prefix="execution_summary_",
                dir=output_path.parent,
            )

            os.close(file_descriptor)
            temporary_path = Path(temporary_name)

            with pd.ExcelWriter(
                temporary_path,
                engine="openpyxl",
            ) as writer:

                dataframe.to_excel(
                    writer,
                    sheet_name="Execution Summary",
                    index=False,
                )

            # Verify the temporary workbook before publication.
            check_workbook = load_workbook(
                temporary_path,
                read_only=True,
                data_only=False,
            )

            try:
                required_sheet = "Execution Summary"

                if required_sheet not in check_workbook.sheetnames:
                    raise ExecutionSummaryError(
                        "Execution summary verification failed: "
                        "worksheet is missing."
                    )

                check_sheet = check_workbook[required_sheet]

                if check_sheet.max_row - 1 != len(dataframe):
                    raise ExecutionSummaryError(
                        "Execution summary verification failed: "
                        "row count does not match."
                    )

                if check_sheet.max_column != len(self.SUMMARY_COLUMNS):
                    raise ExecutionSummaryError(
                        "Execution summary verification failed: "
                        "column count does not match."
                    )

                exported_headers = [
                    check_sheet.cell(row=1, column=column).value
                    for column in range(1, check_sheet.max_column + 1)
                ]

                if exported_headers != self.SUMMARY_COLUMNS:
                    raise ExecutionSummaryError(
                        "Execution summary verification failed: "
                        "column headers do not match."
                    )

            finally:
                check_workbook.close()

            self._publish_without_overwrite(
                temporary_path,
                output_path,
            )

            temporary_path = None

        except ExecutionSummaryError:
            raise

        except Exception as exc:
            raise ExecutionSummaryError(
                f"Could not export execution summary: {exc}"
            ) from exc

        finally:
            if temporary_path is not None and temporary_path.exists():
                try:
                    temporary_path.unlink()
                except OSError:
                    pass

        return {
            "status": "SUCCESS",
            "output_file": str(output_path),
            "total_rows": len(dataframe),
            "total_sheets": 1,
            "export_verified": True,
        }
