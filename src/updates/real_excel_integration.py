
"""
Real Excel Integration

Connects:
1. Excel ingestion
2. Column mapping
3. Data cleaning
4. Product matching
5. Update proposal generation
6. Manual approval and rejection
7. Update engine execution
8. Safe Excel export
9. Export validation
10. Audit report generation
11. Original file integrity verification
12. Matching report generation
13. Consolidated execution summary generation and export

Safety:
- Dry-run remains the default workflow.
- No proposal is approved automatically.
- Only explicitly approved READY_FOR_REVIEW proposals are applied.
- Original Excel files are never overwritten.
- Existing output files are never silently overwritten.
- Catalogue row alignment is checked before export.
- Failed exports are cleaned up.
- Matching reports do not approve or apply updates.
- Approved execution summaries are exported separately.
"""

import hashlib
from pathlib import Path

import pandas as pd

from src.reporting.execution_summary import (
    ExecutionSummary,
    ExecutionSummaryError,
)

from src.ingestion.excel_reader import read_excel_file
from src.ingestion.column_mapper import (
    map_columns,
    standardize_dataframe,
)

from src.preprocessing.data_cleaner import DataCleaner
from src.matching.matching_engine import MatchingEngine

from src.updates.update_proposal import UpdateProposal
from src.updates.update_engine import UpdateEngine

from src.services.approval_service import (
    ApprovalService,
    ApprovalServiceError,
)

from src.reporting.excel_exporter import (
    ExcelExporter,
    ExcelExportError,
)

from src.reporting.audit_report import (
    AuditReport,
    AuditReportError,
)

from src.reporting.matching_report import (
    MatchingReport,
    MatchingReportError,
)

from src.validation.update_validator import (
    UpdateValidator,
    UpdateValidationError,
)


class RealExcelIntegrationError(Exception):
    """Raised when real Excel integration fails."""


class RealExcelIntegration:

    def __init__(
        self,
        catalogue_path="input/product_catalogue.xlsx",
        farmer_path="input/farmer_extract.xlsx",
    ):

        self.catalogue_path = Path(catalogue_path)
        self.farmer_path = Path(farmer_path)

        self.cleaner = DataCleaner()
        self.matching_engine = MatchingEngine()
        self.proposal_engine = UpdateProposal()
        self.update_engine = UpdateEngine()

        self.approval_service = ApprovalService()
        self.excel_exporter = ExcelExporter()
        self.update_validator = UpdateValidator()
        self.audit_report = AuditReport()

        self.matching_report = MatchingReport()
        self.execution_summary = ExecutionSummary()

    # -------------------------------------------------
    # File integrity
    # -------------------------------------------------

    @staticmethod
    def _file_hash(path):

        path = Path(path)

        if not path.exists():
            raise RealExcelIntegrationError(
                f"File does not exist: {path}"
            )

        digest = hashlib.sha256()

        with path.open("rb") as file:

            for chunk in iter(
                lambda: file.read(1024 * 1024),
                b"",
            ):
                digest.update(chunk)

        return digest.hexdigest()

    def _capture_source_hashes(self):

        return {
            "catalogue": self._file_hash(
                self.catalogue_path
            ),
            "farmer": self._file_hash(
                self.farmer_path
            ),
        }

    def _verify_source_hashes(self, original_hashes):

        current_hashes = self._capture_source_hashes()

        catalogue_unchanged = (
            original_hashes["catalogue"]
            == current_hashes["catalogue"]
        )

        farmer_unchanged = (
            original_hashes["farmer"]
            == current_hashes["farmer"]
        )

        if not catalogue_unchanged:
            raise RealExcelIntegrationError(
                "Original catalogue Excel file was modified."
            )

        if not farmer_unchanged:
            raise RealExcelIntegrationError(
                "Original farmer Excel file was modified."
            )

        return {
            "catalogue_file_unchanged": catalogue_unchanged,
            "farmer_file_unchanged": farmer_unchanged,
        }

    # -------------------------------------------------
    # Output path validation
    # -------------------------------------------------

    def _validate_output_paths(self, output_paths):
        """
        Validate output paths before creating any files.

        Prevents:
        - Existing output files being overwritten.
        - Two output files using the same path.
        - Output files overwriting original input files.
        """

        resolved_paths = [
            Path(path).resolve()
            for path in output_paths
        ]

        if len(resolved_paths) != len(set(resolved_paths)):
            raise RealExcelIntegrationError(
                "All output paths must be different."
            )

        source_paths = {
            self.catalogue_path.resolve(),
            self.farmer_path.resolve(),
        }

        for path in resolved_paths:

            if path in source_paths:
                raise RealExcelIntegrationError(
                    f"Output cannot overwrite an original input file: {path}"
                )

            if path.exists():
                raise RealExcelIntegrationError(
                    f"Output file already exists: {path}. "
                    "Choose another output path."
                )

        return resolved_paths

    # -------------------------------------------------
    # Excel ingestion
    # -------------------------------------------------

    def _load_excel_files(self):

        if not self.catalogue_path.exists():
            raise RealExcelIntegrationError(
                f"Catalogue file not found: {self.catalogue_path}"
            )

        if not self.farmer_path.exists():
            raise RealExcelIntegrationError(
                f"Farmer extract file not found: {self.farmer_path}"
            )

        catalogue_raw = read_excel_file(
            str(self.catalogue_path)
        )

        farmer_raw = read_excel_file(
            str(self.farmer_path)
        )

        if catalogue_raw.empty:
            raise RealExcelIntegrationError(
                "Catalogue Excel file is empty."
            )

        if farmer_raw.empty:
            raise RealExcelIntegrationError(
                "Farmer Excel file is empty."
            )

        return catalogue_raw, farmer_raw

    # -------------------------------------------------
    # Column mapping
    # -------------------------------------------------

    def _standardize_data(
        self,
        catalogue_raw,
        farmer_raw,
    ):

        catalogue_mapping = map_columns(
            catalogue_raw,
            "catalogue",
        )

        farmer_mapping = map_columns(
            farmer_raw,
            "farmer",
        )

        if catalogue_mapping["status"] != "SUCCESS":
            raise RealExcelIntegrationError(
                f"Catalogue mapping failed: {catalogue_mapping}"
            )

        if farmer_mapping["status"] != "SUCCESS":
            raise RealExcelIntegrationError(
                f"Farmer mapping failed: {farmer_mapping}"
            )

        catalogue_mapped = standardize_dataframe(
            catalogue_raw,
            catalogue_mapping,
        )

        farmer_mapped = standardize_dataframe(
            farmer_raw,
            farmer_mapping,
        )

        return catalogue_mapped, farmer_mapped

    # -------------------------------------------------
    # Data cleaning
    # -------------------------------------------------

    def _clean_data(
        self,
        catalogue_mapped,
        farmer_mapped,
    ):

        catalogue_clean = self.cleaner.clean_catalogue(
            catalogue_mapped
        )

        farmer_clean = self.cleaner.clean_farmer_extract(
            farmer_mapped
        )

        return catalogue_clean, farmer_clean

    # -------------------------------------------------
    # Catalogue row alignment
    # -------------------------------------------------

    @staticmethod
    def _validate_catalogue_alignment(
        catalogue_raw,
        catalogue_clean,
    ):
        """
        The exporter maps catalogue_index to an Excel row using:

            Excel row = header_row + 1 + catalogue_index

        Therefore, cleaning must preserve the original row positions.
        """

        if len(catalogue_raw) != len(catalogue_clean):
            raise RealExcelIntegrationError(
                "Catalogue row count changed during preprocessing. "
                "Safe Excel row alignment cannot be guaranteed."
            )

        expected_indexes = list(range(len(catalogue_raw)))

        actual_indexes = catalogue_clean.index.tolist()

        if actual_indexes != expected_indexes:
            raise RealExcelIntegrationError(
                "Cleaned catalogue indexes do not align with "
                "the original Excel worksheet rows. Export blocked."
            )

    # -------------------------------------------------
    # Matching
    # -------------------------------------------------

    def _match_products(
        self,
        farmer_clean,
        catalogue_clean,
    ):

        matching_results = self.matching_engine.run(
            farmer_clean,
            catalogue_clean,
        )

        if "exact_results" not in matching_results:
            raise RealExcelIntegrationError(
                "Matching Engine did not return exact_results."
            )

        if "summary" not in matching_results:
            raise RealExcelIntegrationError(
                "Matching Engine did not return a summary."
            )

        return matching_results

    # -------------------------------------------------
    # Proposal generation
    # -------------------------------------------------

    def _generate_proposals(
        self,
        farmer_clean,
        catalogue_clean,
        matching_results,
    ):

        proposals = self.proposal_engine.generate_proposals(
            farmer_df=farmer_clean,
            catalogue_df=catalogue_clean,
            matching_results=matching_results["exact_results"],
            stock_semantics_confirmed=True,
        )

        proposal_summary = self.proposal_engine.get_summary(
            proposals
        )

        return proposals, proposal_summary

    # -------------------------------------------------
    # Dry-run execution
    # -------------------------------------------------

    def _execute_dry_run(
        self,
        catalogue_clean,
        proposals,
    ):

        if proposals.empty:
            return None

        update_result = self.update_engine.execute(
            catalogue=catalogue_clean,
            proposals=proposals,
            approved_proposal_ids=None,
        )

        return update_result

    # -------------------------------------------------
    # Complete dry-run integration
    # -------------------------------------------------

    def run(self):

        print("\nREAL EXCEL INTEGRATION")
        print("=" * 65)

        original_hashes = self._capture_source_hashes()

        # 1. Load Excel files.
        print("\n1. EXCEL INGESTION")
        print("-" * 65)

        catalogue_raw, farmer_raw = self._load_excel_files()

        catalogue_raw_snapshot = catalogue_raw.copy(deep=True)
        farmer_raw_snapshot = farmer_raw.copy(deep=True)

        print(f"Catalogue rows: {len(catalogue_raw)}")
        print(f"Farmer rows: {len(farmer_raw)}")

        # 2. Standardize columns.
        print("\n2. COLUMN MAPPING")
        print("-" * 65)

        catalogue_mapped, farmer_mapped = (
            self._standardize_data(
                catalogue_raw,
                farmer_raw,
            )
        )

        print("Catalogue mapping: SUCCESS")
        print("Farmer mapping: SUCCESS")

        # 3. Clean data.
        print("\n3. DATA PREPROCESSING")
        print("-" * 65)

        catalogue_clean, farmer_clean = self._clean_data(
            catalogue_mapped,
            farmer_mapped,
        )

        print(f"Clean catalogue rows: {len(catalogue_clean)}")
        print(f"Clean farmer rows: {len(farmer_clean)}")

        self._validate_catalogue_alignment(
            catalogue_raw,
            catalogue_clean,
        )

        catalogue_clean_snapshot = catalogue_clean.copy(
            deep=True
        )

        # 4. Matching.
        print("\n4. PRODUCT MATCHING")
        print("-" * 65)

        matching_results = self._match_products(
            farmer_clean,
            catalogue_clean,
        )

        matching_summary = matching_results["summary"]

        for key, value in matching_summary.items():
            print(f"{key}: {value}")

        # 5. Generate proposals.
        print("\n5. UPDATE PROPOSAL GENERATION")
        print("-" * 65)

        proposals, proposal_summary = self._generate_proposals(
            farmer_clean,
            catalogue_clean,
            matching_results,
        )

        print("\nPROPOSAL SUMMARY")

        for key, value in proposal_summary.items():
            print(f"{key}: {value}")

        if not proposals.empty:

            print("\nGENERATED PROPOSALS")

            print(
                proposals[
                    [
                        "proposal_id",
                        "proposal_type",
                        "item_code",
                        "validation_status",
                        "approval_status",
                    ]
                ].to_string(index=False)
            )

        else:
            print("No eligible proposals generated.")

        # 6. Execute in dry-run mode.
        print("\n6. UPDATE ENGINE DRY RUN")
        print("-" * 65)

        update_result = self._execute_dry_run(
            catalogue_clean,
            proposals,
        )

        if update_result is not None:

            print(
                "Transaction ID:",
                update_result["transaction_id"],
            )

            print(
                "Original catalogue unchanged:",
                update_result["original_catalogue_unchanged"],
            )

            print("\nEXECUTION RESULTS")

            for result in update_result["execution_results"]:
                print(result)

            print("\nAUDIT SUMMARY")

            for key, value in update_result["audit_summary"].items():
                print(f"{key}: {value}")

        else:

            print(
                "Update Engine skipped because there are no proposals."
            )

        # 7. Verify original in-memory data.
        print("\n7. DATA INTEGRITY VERIFICATION")
        print("-" * 65)

        pd.testing.assert_frame_equal(
            catalogue_raw,
            catalogue_raw_snapshot,
        )

        pd.testing.assert_frame_equal(
            farmer_raw,
            farmer_raw_snapshot,
        )

        pd.testing.assert_frame_equal(
            catalogue_clean,
            catalogue_clean_snapshot,
        )

        print("Original catalogue DataFrame: UNCHANGED")
        print("Original farmer DataFrame: UNCHANGED")
        print("Cleaned catalogue DataFrame: UNCHANGED")

        # 8. Verify original files.
        integrity_result = self._verify_source_hashes(
            original_hashes
        )

        print("Original catalogue Excel file: UNCHANGED")
        print("Original farmer Excel file: UNCHANGED")

        # 9. Confirm dry-run safety.
        if update_result is not None:

            execution_statuses = [
                result.get("status")
                for result in update_result["execution_results"]
            ]

            if "APPLIED" in execution_statuses:
                raise RealExcelIntegrationError(
                    "A proposal was unexpectedly applied during dry run."
                )

            if not update_result["original_catalogue_unchanged"]:
                raise RealExcelIntegrationError(
                    "Update Engine reported that the original "
                    "catalogue changed."
                )

        print("\nINTEGRATION SUMMARY")
        print("=" * 65)
        print("Excel ingestion: PASSED")
        print("Column mapping: PASSED")
        print("Data preprocessing: PASSED")
        print("Product matching: PASSED")
        print("Proposal generation: PASSED")
        print("Dry-run execution: PASSED")
        print("Original file integrity: PASSED")

        print("\nREAL EXCEL INTEGRATION COMPLETED SUCCESSFULLY!")

        return {
            "catalogue_raw": catalogue_raw,
            "farmer_raw": farmer_raw,
            "catalogue_clean": catalogue_clean,
            "farmer_clean": farmer_clean,
            "matching_results": matching_results,
            "proposals": proposals,
            "proposal_summary": proposal_summary,
            "update_result": update_result,
            **integrity_result,
        }

    # -------------------------------------------------
    # Module 14: Matching report integration
    # -------------------------------------------------

    def run_with_matching_report(
        self,
        output_path="output/matching_report_v2.xlsx",
    ):
        """
        Run the complete dry-run workflow and generate
        a matching report from the actual matching results.
        """

        print("\nMATCHING REPORT INTEGRATION")
        print("=" * 65)

        output_path = Path(output_path).resolve()

        self._validate_output_paths([output_path])

        print("\n1. RUNNING DRY-RUN WORKFLOW")
        print("-" * 65)

        workflow = self.run()

        matching_results = workflow["matching_results"]

        print("\n2. GENERATING MATCHING REPORT")
        print("-" * 65)

        report_result = self.matching_report.export_report(
            matching_results=matching_results,
            output_path=output_path,
        )

        print("\nMATCHING REPORT SUMMARY")
        print("-" * 65)

        print("Report status:", report_result["status"])
        print("Report file:", report_result["output_file"])
        print("Worksheets:", report_result["total_sheets"])

        print("\nMATCHING REPORT WORKFLOW COMPLETED SUCCESSFULLY!")

        return {
            **workflow,
            "matching_report_result": report_result,
        }

    # -------------------------------------------------
    # Module 14: Consolidated dry-run execution summary
    # -------------------------------------------------

    def run_with_execution_summary(
        self,
        output_path="output/execution_summary.xlsx",
    ):
        """
        Run the dry-run workflow and export its consolidated
        execution summary.

        This method never approves or applies proposals.
        """

        output_path = Path(output_path).resolve()

        self._validate_output_paths([output_path])

        workflow = self.run()

        execution_summary = self.execution_summary.build_summary(
            workflow=workflow,
            workflow_type="DRY_RUN",
        )

        summary_export = self.execution_summary.export_summary(
            summary=execution_summary,
            output_path=output_path,
        )

        return {
            **workflow,
            "execution_summary": execution_summary,
            "execution_summary_export": summary_export,
        }

    # -------------------------------------------------
    # Manual approval and approved Excel export
    # -------------------------------------------------

    def run_approved_export(
        self,
        approved_proposal_ids,
        output_path="output/updated_catalogue.xlsx",
        audit_output_path="output/update_audit.xlsx",
        execution_summary_output_path=(
            "output/approved_execution_summary.xlsx"
        ),
    ):
        """
        Run the complete workflow with explicitly approved proposals.

        Workflow:
        1. Run the existing dry-run workflow.
        2. Retrieve reviewable proposals.
        3. Approve only explicitly supplied proposal IDs.
        4. Execute approved proposals through UpdateEngine.
        5. Export approved changes into a separate workbook.
        6. Validate the exported workbook.
        7. Generate and export an audit report.
        8. Build and export the consolidated execution summary.
        9. Verify original input file hashes.

        No proposal is approved automatically.
        """

        print("\nAPPROVED EXCEL EXPORT WORKFLOW")
        print("=" * 65)

        output_path, audit_output_path, execution_summary_output_path = (
            self._validate_output_paths(
                [
                    output_path,
                    audit_output_path,
                    execution_summary_output_path,
                ]
            )
        )

        original_hashes = self._capture_source_hashes()

        created_outputs = []

        try:

            # Step 1: Prepare data and proposals.
            print("\n1. PREPARING PROPOSALS")
            print("-" * 65)

            workflow = self.run()

            proposals = workflow["proposals"]
            catalogue_clean = workflow["catalogue_clean"]

            if proposals.empty:
                raise RealExcelIntegrationError(
                    "No proposals are available for approval."
                )

            self._validate_catalogue_alignment(
                workflow["catalogue_raw"],
                catalogue_clean,
            )

            # Step 2: Retrieve reviewable proposals.
            print("\n2. MANUAL APPROVAL")
            print("-" * 65)

            reviewable = (
                self.approval_service.get_reviewable_proposals(
                    proposals
                )
            )

            if reviewable.empty:
                raise RealExcelIntegrationError(
                    "There are no proposals ready for manual review."
                )

            print("\nPROPOSALS AVAILABLE FOR REVIEW")

            print(
                reviewable[
                    [
                        "proposal_id",
                        "proposal_type",
                        "item_code",
                        "product_name",
                        "old_value",
                        "new_value",
                        "validation_status",
                        "approval_status",
                    ]
                ].to_string(index=False)
            )

            # Step 3: Approve explicitly selected IDs.
            approved_proposals = (
                self.approval_service.approve_proposals(
                    proposals,
                    approved_proposal_ids,
                )
            )

            approved_ids = (
                self.approval_service.get_approved_proposal_ids(
                    approved_proposals
                )
            )

            if not approved_ids:
                raise RealExcelIntegrationError(
                    "No valid proposals were approved. "
                    "Nothing will be exported."
                )

            approval_summary = (
                self.approval_service.get_summary(
                    approved_proposals
                )
            )

            print("\nAPPROVAL SUMMARY")

            for key, value in approval_summary.items():
                print(f"{key}: {value}")

            print("\nEXPLICITLY APPROVED IDS")

            for proposal_id in approved_ids:
                print(proposal_id)

            # Step 4: Execute approved proposals.
            print("\n3. UPDATE ENGINE EXECUTION")
            print("-" * 65)

            update_result = self.update_engine.execute(
                catalogue=catalogue_clean,
                proposals=approved_proposals,
                approved_proposal_ids=approved_ids,
            )

            execution_results = update_result[
                "execution_results"
            ]

            applied_ids = {
                str(result.get("proposal_id"))
                for result in execution_results
                if result.get("status") == "APPLIED"
            }

            expected_ids = {
                str(proposal_id)
                for proposal_id in approved_ids
            }

            if applied_ids != expected_ids:
                raise RealExcelIntegrationError(
                    "Update Engine applied proposal IDs do not "
                    "match the explicitly approved proposal IDs. "
                    f"Expected: {sorted(expected_ids)}; "
                    f"Applied: {sorted(applied_ids)}"
                )

            if not update_result["original_catalogue_unchanged"]:
                raise RealExcelIntegrationError(
                    "Original in-memory catalogue was modified."
                )

            print("Update Engine transaction: COMMITTED")
            print("Approved proposals applied:", len(applied_ids))

            # Step 5: Export approved catalogue updates.
            print("\n4. SAFE EXCEL EXPORT")
            print("-" * 65)

            # Track the path before export so a partially created file
            # is also removed if the exporter raises an exception.
            created_outputs.append(output_path)

            export_result = (
                self.excel_exporter.export_approved_updates(
                    input_path=self.catalogue_path,
                    output_path=output_path,
                    proposals=approved_proposals,
                    approved_proposal_ids=approved_ids,
                    sheet_name="Products",
                    header_row=1,
                )
            )

            if not output_path.exists():
                raise RealExcelIntegrationError(
                    "Catalogue exporter reported success, "
                    "but the output file was not created."
                )

            print("Export status:", export_result["status"])
            print("Export file:", export_result["output_file"])
            print(
                "Applied updates:",
                export_result["total_approved_proposals"],
            )

            # Step 6: Validate exported workbook.
            print("\n5. EXPORTED WORKBOOK VALIDATION")
            print("-" * 65)

            validation_result = (
                self.update_validator.validate_exported_workbook(
                    input_path=self.catalogue_path,
                    output_path=output_path,
                    proposals=approved_proposals,
                    approved_proposal_ids=approved_ids,
                    sheet_name="Products",
                    header_row=1,
                )
            )

            print("Validation status:", validation_result["status"])
            print("Validation issues:", validation_result["issue_count"])

            if validation_result["status"] != "PASSED":
                raise RealExcelIntegrationError(
                    "Exported workbook validation failed: "
                    f"{validation_result['issues']}"
                )

            # Step 7: Generate audit report.
            print("\n6. AUDIT REPORT")
            print("-" * 65)

            audit_dataframe = self.audit_report.generate_report(
                self.update_engine.audit_logger
            )

            audit_summary = self.audit_report.get_summary(
                audit_dataframe
            )

            # Track the path before export so partial audit files are cleaned up.
            created_outputs.append(audit_output_path)

            audit_export_result = (
                self.audit_report.export_report(
                    audit_dataframe,
                    audit_output_path,
                )
            )

            if not audit_output_path.exists():
                raise RealExcelIntegrationError(
                    "Audit exporter reported success, "
                    "but the audit file was not created."
                )

            print("Audit export status:", audit_export_result["status"])
            print("Audit file:", audit_export_result["output_file"])

            print("\nAUDIT SUMMARY")

            for key, value in audit_summary.items():
                print(f"{key}: {value}")

            # Step 8: Verify original files before final summary.
            print("\n7. ORIGINAL FILE INTEGRITY")
            print("-" * 65)

            integrity_result = self._verify_source_hashes(
                original_hashes
            )

            print("Original catalogue file: UNCHANGED")
            print("Original farmer file: UNCHANGED")

            # Step 9: Build consolidated execution summary.
            print("\n8. CONSOLIDATED EXECUTION SUMMARY")
            print("-" * 65)

            # IMPORTANT:
            # The original workflow contains the dry-run update_result.
            # Replace it with the actual approved execution result
            # when building the approved execution summary.
            #
            # This ensures that the summary reports APPLIED updates
            # instead of incorrectly reporting dry-run SKIPPED updates.

            approved_workflow = {
                **workflow,
                "update_result": update_result,
            }

            execution_summary = (
                self.execution_summary.build_summary(
                    workflow=approved_workflow,
                    workflow_type="APPROVED_EXPORT",
                    approval_summary=approval_summary,
                    export_result=export_result,
                    validation_result=validation_result,
                    audit_summary=audit_summary,
                )
            )

            # Step 10: Export consolidated execution summary.
            print("\n9. EXECUTION SUMMARY EXPORT")
            print("-" * 65)

            # Track the path before export so partial summary files are cleaned up.
            created_outputs.append(execution_summary_output_path)

            execution_summary_export = (
                self.execution_summary.export_summary(
                    summary=execution_summary,
                    output_path=execution_summary_output_path,
                )
            )

            if not execution_summary_output_path.exists():
                raise RealExcelIntegrationError(
                    "Execution summary exporter reported success, "
                    "but the summary file was not created."
                )

            print(
                "Execution summary status:",
                execution_summary_export["status"],
            )

            print(
                "Execution summary file:",
                execution_summary_export["output_file"],
            )

            print(
                "Execution summary rows:",
                execution_summary_export["total_rows"],
            )

            # Step 11: Verify original files again.
            integrity_result = self._verify_source_hashes(
                original_hashes
            )

            # Final success.
            print("\nAPPROVED EXPORT SUMMARY")
            print("=" * 65)
            print("Manual approval: PASSED")
            print("Update Engine execution: PASSED")
            print("Excel export: PASSED")
            print("Export validation: PASSED")
            print("Audit report: PASSED")
            print("Execution summary export: PASSED")
            print("Original file integrity: PASSED")

            print("\nOUTPUT FILES")
            print("-" * 65)
            print("Catalogue:", output_path)
            print("Audit:", audit_output_path)
            print("Execution summary:", execution_summary_output_path)

            print("\nAPPROVED EXCEL EXPORT COMPLETED SUCCESSFULLY!")

            return {
                "status": "SUCCESS",
                "approved_proposal_ids": approved_ids,
                "approval_summary": approval_summary,
                "update_result": update_result,
                "export_result": export_result,
                "validation_result": validation_result,
                "audit_report": audit_dataframe,
                "audit_summary": audit_summary,
                "audit_export_result": audit_export_result,
                "execution_summary": execution_summary,
                "execution_summary_export": execution_summary_export,
                "catalogue_output": str(output_path),
                "audit_output": str(audit_output_path),
                "execution_summary_output": str(
                    execution_summary_output_path
                ),
                **integrity_result,
            }

        except Exception as exc:

            # Remove only files created by this workflow.
            for created_path in reversed(created_outputs):

                try:
                    if created_path.exists():
                        created_path.unlink()

                except OSError as cleanup_error:
                    print(
                        "WARNING: Could not remove failed output:",
                        created_path,
                        cleanup_error,
                    )

            if isinstance(
                exc,
                (
                    ApprovalServiceError,
                    ExcelExportError,
                    AuditReportError,
                    UpdateValidationError,
                    MatchingReportError,
                    ExecutionSummaryError,
                    RealExcelIntegrationError,
                ),
            ):
                raise

            raise RealExcelIntegrationError(
                f"Approved export workflow failed: {exc}"
            ) from exc


if __name__ == "__main__":

    integration = RealExcelIntegration()
    integration.run()
