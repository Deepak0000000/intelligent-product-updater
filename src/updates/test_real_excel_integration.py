"""
Real Excel Integration Tests

Tests the complete pipeline using actual Excel files.

Test coverage:
1. Excel ingestion
2. Data preprocessing
3. Product matching
4. Update proposal generation
5. Manual approval requirement
6. Update Engine dry-run execution
7. Audit logging
8. Original Excel file integrity
9. Approved export workflow
10. Approved execution summary accuracy
11. Exported workbook verification
12. Existing output file protection
13. Duplicate output path protection
14. Original input file protection
15. Failed catalogue export cleanup
16. Failed audit export cleanup
17. Failed execution summary export cleanup

Safety:
- Dry-run remains the default workflow.
- Approved exports use explicitly selected proposal IDs.
- Original Excel files must never be modified.
- Test output files are written to pytest temporary directories.
"""
import shutil
import pandas as pd
import pytest

from src.updates.real_excel_integration import (
    RealExcelIntegration,
    RealExcelIntegrationError,
)


def test_real_excel_integration():

    print("\nTESTING COMPLETE REAL EXCEL INTEGRATION")
    print("=" * 65)

    integration = RealExcelIntegration()

    result = integration.run()

    # ---------------------------------------------
    # 1. Verify Excel ingestion
    # ---------------------------------------------

    assert not result["catalogue_raw"].empty
    assert not result["farmer_raw"].empty

    print("\nExcel ingestion test passed!")

    # ---------------------------------------------
    # 2. Verify preprocessing
    # ---------------------------------------------

    assert len(result["catalogue_clean"]) == len(
        result["catalogue_raw"]
    )

    assert len(result["farmer_clean"]) == len(
        result["farmer_raw"]
    )

    print("Data preprocessing test passed!")

    # ---------------------------------------------
    # 3. Verify matching
    # ---------------------------------------------

    matching_results = result["matching_results"]

    assert "exact_results" in matching_results
    assert "fuzzy_results" in matching_results
    assert "summary" in matching_results

    assert len(matching_results["exact_results"]) == len(
        result["farmer_clean"]
    )

    print("Matching engine integration test passed!")

    # ---------------------------------------------
    # 4. Verify proposal generation
    # ---------------------------------------------

    proposals = result["proposals"]

    assert isinstance(proposals, pd.DataFrame)
    assert not proposals.empty

    assert "proposal_id" in proposals.columns
    assert "proposal_type" in proposals.columns
    assert "validation_status" in proposals.columns
    assert "approval_status" in proposals.columns

    assert proposals["proposal_id"].is_unique

    print("Proposal generation integration test passed!")

    # ---------------------------------------------
    # 5. Verify manual approval requirement
    # ---------------------------------------------

    assert not proposals["approval_status"].eq(
        "APPROVED"
    ).any()

    print("Manual approval safety test passed!")

    # ---------------------------------------------
    # 6. Verify Update Engine dry run
    # ---------------------------------------------

    update_result = result["update_result"]

    assert update_result is not None

    assert update_result["original_catalogue_unchanged"]

    execution_results = update_result["execution_results"]

    assert "APPLIED" not in [
        record.get("status")
        for record in execution_results
    ]

    print("Update Engine dry-run test passed!")

    # ---------------------------------------------
    # 7. Verify audit logging
    # ---------------------------------------------

    audit_summary = update_result["audit_summary"]

    assert isinstance(audit_summary, dict)

    print("Audit logging integration test passed!")

    # ---------------------------------------------
    # 8. Verify original Excel files
    # ---------------------------------------------

    assert result["catalogue_file_unchanged"]
    assert result["farmer_file_unchanged"]

    print("Original Excel file integrity test passed!")

    print("\nALL REAL EXCEL INTEGRATION TESTS PASSED!")


def test_approved_export_execution_summary_uses_approved_results(
    tmp_path,
):
    """
    Verify that the approved execution summary reports
    actual approved updates instead of dry-run results.

    All generated Excel files are written to pytest's
    temporary directory.
    """

    print("\nTESTING APPROVED EXPORT EXECUTION SUMMARY")
    print("=" * 65)

    # ---------------------------------------------
    # 1. Discover reviewable proposals
    # ---------------------------------------------

    discovery_integration = RealExcelIntegration()

    workflow = discovery_integration.run()

    proposals = workflow["proposals"]

    assert isinstance(proposals, pd.DataFrame)
    assert not proposals.empty

    ready_proposals = proposals.loc[
        proposals["validation_status"].eq(
            "READY_FOR_REVIEW"
        )
    ]

    approved_ids = ready_proposals[
        "proposal_id"
    ].tolist()

    assert approved_ids, (
        "Expected at least one proposal ready for review."
    )

    print("\nReviewable proposals discovered:", len(approved_ids))

    # ---------------------------------------------
    # 2. Execute approved export workflow
    # ---------------------------------------------

    approval_integration = RealExcelIntegration()

    result = approval_integration.run_approved_export(
        approved_proposal_ids=approved_ids,
        output_path=(
            tmp_path / "approved_catalogue.xlsx"
        ),
        audit_output_path=(
            tmp_path / "approved_audit.xlsx"
        ),
        execution_summary_output_path=(
            tmp_path / "approved_execution_summary.xlsx"
        ),
    )

    assert result["status"] == "SUCCESS"

    print("\nApproved export workflow completed!")

    # ---------------------------------------------
    # 3. Verify execution summary
    # ---------------------------------------------

    summary = result["execution_summary"]

    assert summary["workflow_type"] == "APPROVED_EXPORT"

    assert summary["workflow_status"] == "SUCCESS"

    execution = summary["execution"]

    assert execution["applied"] == len(approved_ids)

    assert execution["skipped"] == 0

    assert execution["failed"] == 0

    assert summary["approval"]["approved"] == len(
        approved_ids
    )

    print("Approved execution statistics test passed!")

    # ---------------------------------------------
    # 4. Verify exported files
    # ---------------------------------------------

    catalogue_output = (
        tmp_path / "approved_catalogue.xlsx"
    )

    audit_output = (
        tmp_path / "approved_audit.xlsx"
    )

    execution_summary_output = (
        tmp_path / "approved_execution_summary.xlsx"
    )

    assert catalogue_output.exists()
    assert audit_output.exists()
    assert execution_summary_output.exists()

    print("Approved export file creation test passed!")

    # ---------------------------------------------
    # 5. Verify exported execution summary
    # ---------------------------------------------

    exported_summary = pd.read_excel(
        execution_summary_output,
        sheet_name="Execution Summary",
    )

    assert not exported_summary.empty

    applied_row = exported_summary.loc[
        (exported_summary["section"] == "execution")
        & (exported_summary["metric"] == "applied")
    ]

    skipped_row = exported_summary.loc[
        (exported_summary["section"] == "execution")
        & (exported_summary["metric"] == "skipped")
    ]

    assert not applied_row.empty
    assert not skipped_row.empty

    assert int(applied_row.iloc[0]["value"]) == len(
        approved_ids
    )

    assert int(skipped_row.iloc[0]["value"]) == 0

    print("Exported execution summary accuracy test passed!")

    # ---------------------------------------------
    # 6. Verify original Excel files
    # ---------------------------------------------

    assert result["catalogue_file_unchanged"]
    assert result["farmer_file_unchanged"]

    print("Approved workflow file integrity test passed!")

    print(
        "\nALL APPROVED EXPORT INTEGRATION TESTS PASSED!"
    )


# =================================================
# OUTPUT SAFETY TESTS
# =================================================


def test_output_path_validation_rejects_existing_file(
    tmp_path,
):
    """
    Existing output files must never be overwritten.
    """

    print("\nTESTING EXISTING OUTPUT FILE PROTECTION")

    integration = RealExcelIntegration()

    existing_file = tmp_path / "existing_output.xlsx"

    original_content = "Existing file must be preserved."

    existing_file.write_text(
        original_content,
        encoding="utf-8",
    )

    with pytest.raises(
        RealExcelIntegrationError,
        match="Output file already exists",
    ):

        integration._validate_output_paths([
            existing_file
        ])

    assert existing_file.exists()

    assert existing_file.read_text(
        encoding="utf-8"
    ) == original_content

    print("Existing output file protection test passed!")


def test_output_path_validation_rejects_duplicate_paths(
    tmp_path,
):
    """
    Two output files must not use the same path.
    """

    print("\nTESTING DUPLICATE OUTPUT PATH PROTECTION")

    integration = RealExcelIntegration()

    duplicate_path = tmp_path / "duplicate_output.xlsx"

    with pytest.raises(
        RealExcelIntegrationError,
        match="All output paths must be different",
    ):

        integration._validate_output_paths([
            duplicate_path,
            duplicate_path,
        ])

    assert not duplicate_path.exists()

    print("Duplicate output path protection test passed!")


@pytest.mark.parametrize(
    "source_attribute",
    [
        "catalogue_path",
        "farmer_path",
    ],
)
def test_output_path_validation_protects_original_files(
    source_attribute,
):
    """
    Original input Excel files must never be used
    as output destinations.
    """

    print(
        "\nTESTING ORIGINAL INPUT FILE PROTECTION:",
        source_attribute,
    )

    integration = RealExcelIntegration()

    original_path = getattr(
        integration,
        source_attribute,
    )

    assert original_path.exists()

    with pytest.raises(
        RealExcelIntegrationError,
        match="Output cannot overwrite an original input file",
    ):

        integration._validate_output_paths([
            original_path
        ])

    assert original_path.exists()

    print(
        "Original input file protection test passed!"
    )


def test_failed_catalogue_export_removes_partial_file(
    tmp_path,
    monkeypatch,
):
    """
    Simulate a catalogue exporter that creates a partial
    file and then raises an exception.

    Verify:
    1. The partial output file is deleted.
    2. Audit and summary files are not created.
    3. Original input files remain unchanged.
    """

    print("\nTESTING FAILED CATALOGUE EXPORT CLEANUP")
    print("=" * 65)

    # ---------------------------------------------
    # 1. Discover an explicitly reviewable proposal
    # ---------------------------------------------

    integration = RealExcelIntegration()

    workflow = integration.run()

    proposals = workflow["proposals"]

    ready_proposals = proposals.loc[
        proposals["validation_status"].eq(
            "READY_FOR_REVIEW"
        )
    ]

    approved_ids = ready_proposals[
        "proposal_id"
    ].tolist()

    assert approved_ids, (
        "Expected at least one proposal ready for review."
    )

    # ---------------------------------------------
    # 2. Capture original file hashes
    # ---------------------------------------------

    catalogue_hash_before = integration._file_hash(
        integration.catalogue_path
    )

    farmer_hash_before = integration._file_hash(
        integration.farmer_path
    )

    # ---------------------------------------------
    # 3. Define output paths
    # ---------------------------------------------

    catalogue_output = (
        tmp_path / "failed_catalogue.xlsx"
    )

    audit_output = (
        tmp_path / "failed_audit.xlsx"
    )

    summary_output = (
        tmp_path / "failed_summary.xlsx"
    )

    # ---------------------------------------------
    # 4. Simulate partial export failure
    # ---------------------------------------------

    def create_partial_file_then_fail(**kwargs):

        partial_output = kwargs["output_path"]

        partial_output.write_bytes(
            b"PARTIAL EXCEL EXPORT"
        )

        assert partial_output.exists()

        raise RuntimeError(
            "Simulated catalogue export failure."
        )

    monkeypatch.setattr(
        integration.excel_exporter,
        "export_approved_updates",
        create_partial_file_then_fail,
    )

    # ---------------------------------------------
    # 5. Execute workflow and expect failure
    # ---------------------------------------------

    with pytest.raises(
        RealExcelIntegrationError,
        match="Approved export workflow failed",
    ):

        integration.run_approved_export(
            approved_proposal_ids=approved_ids,
            output_path=catalogue_output,
            audit_output_path=audit_output,
            execution_summary_output_path=summary_output,
        )

    print("Simulated catalogue export failure detected!")

    # ---------------------------------------------
    # 6. Verify partial output cleanup
    # ---------------------------------------------

    assert not catalogue_output.exists(), (
        "Partial catalogue output was not removed."
    )

    assert not audit_output.exists()

    assert not summary_output.exists()

    print("Partial catalogue file cleanup passed!")

    # ---------------------------------------------
    # 7. Verify original files remain unchanged
    # ---------------------------------------------

    catalogue_hash_after = integration._file_hash(
        integration.catalogue_path
    )

    farmer_hash_after = integration._file_hash(
        integration.farmer_path
    )

    assert catalogue_hash_before == catalogue_hash_after
    assert farmer_hash_before == farmer_hash_after

    print("Original catalogue integrity passed!")
    print("Original farmer file integrity passed!")

    print("\nFAILED CATALOGUE EXPORT CLEANUP TEST PASSED!")


def test_failed_audit_export_removes_catalogue_and_partial_audit(
    tmp_path,
    monkeypatch,
):
    """
    Allow catalogue export to complete, then simulate an audit
    exporter that creates a partial file and raises an exception.

    Verify:
    1. The completed catalogue export is removed.
    2. The partial audit export is removed.
    3. The execution summary is not created.
    4. Original input files remain unchanged.
    """

    print("\nTESTING FAILED AUDIT EXPORT CLEANUP")
    print("=" * 65)

    integration = RealExcelIntegration()

    # Discover a proposal that can be explicitly approved.
    workflow = integration.run()
    proposals = workflow["proposals"]

    ready_proposals = proposals.loc[
        proposals["validation_status"].eq("READY_FOR_REVIEW")
    ]

    approved_ids = ready_proposals["proposal_id"].tolist()

    assert approved_ids, (
        "Expected at least one proposal ready for review."
    )

    catalogue_hash_before = integration._file_hash(
        integration.catalogue_path
    )
    farmer_hash_before = integration._file_hash(
        integration.farmer_path
    )

    catalogue_output = tmp_path / "audit_failure_catalogue.xlsx"
    audit_output = tmp_path / "audit_failure_audit.xlsx"
    summary_output = tmp_path / "audit_failure_summary.xlsx"

    # Catalogue exporter is intentionally left untouched.
    # The real catalogue export and validation must succeed.

    def create_partial_audit_then_fail(
        audit_dataframe,
        output_path,
    ):
        output_path.write_bytes(b"PARTIAL AUDIT EXPORT")

        assert output_path.exists()

        raise RuntimeError(
            "Simulated audit export failure."
        )

    monkeypatch.setattr(
        integration.audit_report,
        "export_report",
        create_partial_audit_then_fail,
    )

    with pytest.raises(
        RealExcelIntegrationError,
        match="Approved export workflow failed",
    ):
        integration.run_approved_export(
            approved_proposal_ids=approved_ids,
            output_path=catalogue_output,
            audit_output_path=audit_output,
            execution_summary_output_path=summary_output,
        )

    # Both the completed catalogue and partial audit output
    # must be removed by the integration cleanup handler.
    assert not catalogue_output.exists(), (
        "Completed catalogue export was not removed "
        "after audit export failure."
    )

    assert not audit_output.exists(), (
        "Partial audit export was not removed."
    )

    assert not summary_output.exists(), (
        "Execution summary should not exist after audit failure."
    )

    assert integration._file_hash(
        integration.catalogue_path
    ) == catalogue_hash_before

    assert integration._file_hash(
        integration.farmer_path
    ) == farmer_hash_before

    print("Completed catalogue export cleanup passed!")
    print("Partial audit export cleanup passed!")
    print("Execution summary absence check passed!")
    print("Original input integrity checks passed!")

    print("\nFAILED AUDIT EXPORT CLEANUP TEST PASSED!")


def test_failed_execution_summary_export_removes_all_outputs(
    tmp_path,
    monkeypatch,
):
    """
    Allow catalogue and audit exports to complete, then simulate
    an execution-summary exporter that creates a partial file
    and raises an exception.

    Verify:
    1. The completed catalogue export is removed.
    2. The completed audit export is removed.
    3. The partial execution summary is removed.
    4. Original input files remain unchanged.
    """

    print("\nTESTING FAILED EXECUTION SUMMARY EXPORT CLEANUP")
    print("=" * 65)

    integration = RealExcelIntegration()

    # Discover a proposal that can be explicitly approved.
    workflow = integration.run()
    proposals = workflow["proposals"]

    ready_proposals = proposals.loc[
        proposals["validation_status"].eq("READY_FOR_REVIEW")
    ]

    approved_ids = ready_proposals["proposal_id"].tolist()

    assert approved_ids, (
        "Expected at least one proposal ready for review."
    )

    catalogue_hash_before = integration._file_hash(
        integration.catalogue_path
    )
    farmer_hash_before = integration._file_hash(
        integration.farmer_path
    )

    catalogue_output = tmp_path / "summary_failure_catalogue.xlsx"
    audit_output = tmp_path / "summary_failure_audit.xlsx"
    summary_output = tmp_path / "summary_failure_summary.xlsx"

    # Catalogue and audit exporters are intentionally left
    # untouched. Both real exports must complete successfully.

    def create_partial_summary_then_fail(
        summary,
        output_path,
    ):
        output_path.write_bytes(
            b"PARTIAL EXECUTION SUMMARY"
        )

        assert output_path.exists()

        raise RuntimeError(
            "Simulated execution summary export failure."
        )

    monkeypatch.setattr(
        integration.execution_summary,
        "export_summary",
        create_partial_summary_then_fail,
    )

    with pytest.raises(
        RealExcelIntegrationError,
        match="Approved export workflow failed",
    ):
        integration.run_approved_export(
            approved_proposal_ids=approved_ids,
            output_path=catalogue_output,
            audit_output_path=audit_output,
            execution_summary_output_path=summary_output,
        )

    # All three paths were registered before their respective
    # export calls, so cleanup must remove every generated file.
    assert not catalogue_output.exists(), (
        "Completed catalogue export was not removed "
        "after execution summary export failure."
    )

    assert not audit_output.exists(), (
        "Completed audit export was not removed "
        "after execution summary export failure."
    )

    assert not summary_output.exists(), (
        "Partial execution summary export was not removed."
    )

    assert integration._file_hash(
        integration.catalogue_path
    ) == catalogue_hash_before

    assert integration._file_hash(
        integration.farmer_path
    ) == farmer_hash_before

    print("Completed catalogue export cleanup passed!")
    print("Completed audit export cleanup passed!")
    print("Partial execution summary cleanup passed!")
    print("Original input integrity checks passed!")

    print(
        "\nFAILED EXECUTION SUMMARY EXPORT CLEANUP TEST PASSED!"
    )



# =================================================
# MODULE 14.7: END-TO-END FAILURE RECOVERY TESTS
# =================================================


def _prepare_failure_recovery_test(integration):
    """
    Discover proposal IDs that are safe to approve explicitly.
    """

    workflow = integration.run()

    proposals = workflow["proposals"]

    ready_proposals = proposals.loc[
        proposals["validation_status"].eq("READY_FOR_REVIEW")
    ]

    approved_ids = ready_proposals["proposal_id"].tolist()

    assert approved_ids, (
        "Expected at least one proposal ready for review."
    )

    return approved_ids


def _capture_original_file_hashes(integration):
    """
    Capture hashes of original input Excel files.
    """

    return {
        "catalogue": integration._file_hash(
            integration.catalogue_path
        ),
        "farmer": integration._file_hash(
            integration.farmer_path
        ),
    }


def _assert_original_files_unchanged(
    integration,
    original_hashes,
):
    """
    Verify that both original Excel files remain unchanged.
    """

    assert integration._file_hash(
        integration.catalogue_path
    ) == original_hashes["catalogue"]

    assert integration._file_hash(
        integration.farmer_path
    ) == original_hashes["farmer"]


def test_failed_catalogue_validation_removes_export(
    tmp_path,
    monkeypatch,
):
    """
    Simulate exported workbook validation failure.

    Expected recovery:
    1. Catalogue export is created.
    2. Validation fails.
    3. Catalogue export is deleted.
    4. Audit and summary exports are never created.
    5. Original input files remain unchanged.
    """

    print("\nTESTING CATALOGUE VALIDATION FAILURE RECOVERY")
    print("=" * 65)

    integration = RealExcelIntegration()

    approved_ids = _prepare_failure_recovery_test(
        integration
    )

    original_hashes = _capture_original_file_hashes(
        integration
    )

    catalogue_output = (
        tmp_path / "validation_failure_catalogue.xlsx"
    )

    audit_output = (
        tmp_path / "validation_failure_audit.xlsx"
    )

    summary_output = (
        tmp_path / "validation_failure_summary.xlsx"
    )

    def simulate_validation_failure(**kwargs):

        assert catalogue_output.exists(), (
            "Catalogue export should exist before validation."
        )

        raise RuntimeError(
            "Simulated catalogue validation failure."
        )

    monkeypatch.setattr(
        integration.update_validator,
        "validate_exported_workbook",
        simulate_validation_failure,
    )

    with pytest.raises(
        RealExcelIntegrationError,
        match="Approved export workflow failed",
    ):

        integration.run_approved_export(
            approved_proposal_ids=approved_ids,
            output_path=catalogue_output,
            audit_output_path=audit_output,
            execution_summary_output_path=summary_output,
        )

    # Verify cleanup.
    assert not catalogue_output.exists(), (
        "Catalogue output was not removed after validation failure."
    )

    assert not audit_output.exists()
    assert not summary_output.exists()

    # Verify original files.
    _assert_original_files_unchanged(
        integration,
        original_hashes,
    )

    print("Catalogue validation failure detected!")
    print("Catalogue export cleanup passed!")
    print("Audit and summary absence checks passed!")
    print("Original input integrity checks passed!")

    print(
        "\nCATALOGUE VALIDATION FAILURE RECOVERY PASSED!"
    )


def test_failed_audit_report_generation_removes_catalogue(
    tmp_path,
    monkeypatch,
):
    """
    Simulate failure during audit report generation.

    Expected recovery:
    1. Catalogue export completes.
    2. Audit report generation fails.
    3. Completed catalogue export is deleted.
    4. Audit and summary files do not exist.
    5. Original input files remain unchanged.
    """

    print("\nTESTING AUDIT REPORT GENERATION FAILURE")
    print("=" * 65)

    integration = RealExcelIntegration()

    approved_ids = _prepare_failure_recovery_test(
        integration
    )

    original_hashes = _capture_original_file_hashes(
        integration
    )

    catalogue_output = (
        tmp_path / "audit_generation_failure_catalogue.xlsx"
    )

    audit_output = (
        tmp_path / "audit_generation_failure_audit.xlsx"
    )

    summary_output = (
        tmp_path / "audit_generation_failure_summary.xlsx"
    )

    def simulate_audit_generation_failure(*args, **kwargs):

        assert catalogue_output.exists(), (
            "Catalogue export should exist before audit generation."
        )

        raise RuntimeError(
            "Simulated audit report generation failure."
        )

    monkeypatch.setattr(
        integration.audit_report,
        "generate_report",
        simulate_audit_generation_failure,
    )

    with pytest.raises(
        RealExcelIntegrationError,
        match="Approved export workflow failed",
    ):

        integration.run_approved_export(
            approved_proposal_ids=approved_ids,
            output_path=catalogue_output,
            audit_output_path=audit_output,
            execution_summary_output_path=summary_output,
        )

    # Verify cleanup.
    assert not catalogue_output.exists(), (
        "Catalogue export was not removed after audit generation failure."
    )

    assert not audit_output.exists()
    assert not summary_output.exists()

    # Verify original files.
    _assert_original_files_unchanged(
        integration,
        original_hashes,
    )

    print("Audit report generation failure detected!")
    print("Completed catalogue export cleanup passed!")
    print("Audit and summary absence checks passed!")
    print("Original input integrity checks passed!")

    print(
        "\nAUDIT REPORT GENERATION FAILURE RECOVERY PASSED!"
    )


def test_failed_execution_summary_generation_removes_previous_exports(
    tmp_path,
    monkeypatch,
):
    """
    Simulate failure while building the execution summary.

    Expected recovery:
    1. Catalogue export completes.
    2. Audit report generation and export complete.
    3. Execution summary generation fails.
    4. Catalogue and audit exports are deleted.
    5. Execution summary file does not exist.
    6. Original input files remain unchanged.
    """

    print("\nTESTING EXECUTION SUMMARY GENERATION FAILURE")
    print("=" * 65)

    integration = RealExcelIntegration()

    approved_ids = _prepare_failure_recovery_test(
        integration
    )

    original_hashes = _capture_original_file_hashes(
        integration
    )

    catalogue_output = (
        tmp_path / "summary_generation_failure_catalogue.xlsx"
    )

    audit_output = (
        tmp_path / "summary_generation_failure_audit.xlsx"
    )

    summary_output = (
        tmp_path / "summary_generation_failure_summary.xlsx"
    )

    def simulate_summary_generation_failure(**kwargs):

        assert catalogue_output.exists(), (
            "Catalogue export should exist before summary generation."
        )

        assert audit_output.exists(), (
            "Audit export should exist before summary generation."
        )

        raise RuntimeError(
            "Simulated execution summary generation failure."
        )

    monkeypatch.setattr(
        integration.execution_summary,
        "build_summary",
        simulate_summary_generation_failure,
    )

    with pytest.raises(
        RealExcelIntegrationError,
        match="Approved export workflow failed",
    ):

        integration.run_approved_export(
            approved_proposal_ids=approved_ids,
            output_path=catalogue_output,
            audit_output_path=audit_output,
            execution_summary_output_path=summary_output,
        )

    # Verify all previous exports are removed.
    assert not catalogue_output.exists(), (
        "Catalogue export was not removed after summary generation failure."
    )

    assert not audit_output.exists(), (
        "Audit export was not removed after summary generation failure."
    )

    assert not summary_output.exists()

    # Verify original files.
    _assert_original_files_unchanged(
        integration,
        original_hashes,
    )

    print("Execution summary generation failure detected!")
    print("Catalogue export cleanup passed!")
    print("Audit export cleanup passed!")
    print("Execution summary absence check passed!")
    print("Original input integrity checks passed!")

    print(
        "\nEXECUTION SUMMARY GENERATION FAILURE RECOVERY PASSED!"
    )


def test_original_file_integrity_failure_removes_all_outputs(
    tmp_path,
    monkeypatch,
):
    """
    Simulate original catalogue integrity failure
    during approved export.

    Verify:
    1. Catalogue and audit exports complete.
    2. Original file integrity verification fails.
    3. All generated outputs are removed.
    4. The integrity failure is reported.
    """

    print("\nTESTING ORIGINAL FILE INTEGRITY FAILURE RECOVERY")
    print("=" * 65)

    integration = RealExcelIntegration()

    # Discover explicitly reviewable proposals.
    approved_ids = _prepare_failure_recovery_test(
        integration
    )

    catalogue_output = (
        tmp_path / "integrity_failure_catalogue.xlsx"
    )

    audit_output = (
        tmp_path / "integrity_failure_audit.xlsx"
    )

    summary_output = (
        tmp_path / "integrity_failure_summary.xlsx"
    )

    # Count integrity verification calls.
    verification_calls = {"count": 0}

    original_verify = integration._verify_source_hashes

    def simulate_integrity_failure(original_hashes):

        verification_calls["count"] += 1

        # The first verification happens before execution summary
        # generation. Simulate an integrity failure at that point.
        if verification_calls["count"] == 1:

            raise RealExcelIntegrationError(
                "Original catalogue Excel file was modified."
            )

        return original_verify(original_hashes)

    monkeypatch.setattr(
        integration,
        "_verify_source_hashes",
        simulate_integrity_failure,
    )

    with pytest.raises(
        RealExcelIntegrationError,
        match="Original catalogue Excel file was modified",
    ):

        integration.run_approved_export(
            approved_proposal_ids=approved_ids,
            output_path=catalogue_output,
            audit_output_path=audit_output,
            execution_summary_output_path=summary_output,
        )

    # Verify catalogue and audit exports were removed.
    assert not catalogue_output.exists(), (
        "Catalogue output was not removed after integrity failure."
    )

    assert not audit_output.exists(), (
        "Audit output was not removed after integrity failure."
    )

    assert not summary_output.exists(), (
        "Execution summary should not exist after integrity failure."
    )

    # Verify that integrity verification was attempted.
    assert verification_calls["count"] == 1

    # Original files themselves must remain unchanged.
    assert integration.catalogue_path.exists()
    assert integration.farmer_path.exists()

    print("Original file integrity failure detected!")
    print("Catalogue output cleanup passed!")
    print("Audit output cleanup passed!")
    print("Execution summary absence check passed!")
    print("Original input files still exist!")

    print(
        "\nORIGINAL FILE INTEGRITY FAILURE RECOVERY PASSED!"
    )



def test_original_file_integrity_failure_removes_all_outputs(
    tmp_path,
    monkeypatch,
):
    """
    Simulate an actual source-file modification during
    the final integrity verification.

    Verify that all generated outputs are removed.
    """

    print("\nTESTING FINAL SOURCE INTEGRITY FAILURE")
    print("=" * 65)

    # Use temporary copies so the real input files are protected.
    source_catalogue = tmp_path / "source_catalogue.xlsx"
    source_farmer = tmp_path / "source_farmer.xlsx"

    shutil.copy2(
        "input/product_catalogue.xlsx",
        source_catalogue,
    )

    shutil.copy2(
        "input/farmer_extract.xlsx",
        source_farmer,
    )

    integration = RealExcelIntegration(
        catalogue_path=source_catalogue,
        farmer_path=source_farmer,
    )

    approved_ids = _prepare_failure_recovery_test(
        integration
    )

    # Preserve hashes of the real project input files.
    original_catalogue_hash = integration._file_hash(
        "input/product_catalogue.xlsx"
    )

    original_farmer_hash = integration._file_hash(
        "input/farmer_extract.xlsx"
    )

    catalogue_output = (
        tmp_path / "integrity_failure_catalogue.xlsx"
    )

    audit_output = (
        tmp_path / "integrity_failure_audit.xlsx"
    )

    summary_output = (
        tmp_path / "integrity_failure_summary.xlsx"
    )

    original_verify = integration._verify_source_hashes

    verification_calls = {"count": 0}

    def modify_source_before_final_verification(
        original_hashes,
    ):
        verification_calls["count"] += 1

        # Verification 1: inside run()
        # Verification 2: after audit export
        # Verification 3: after execution summary export
        if verification_calls["count"] == 3:

            with source_farmer.open("ab") as file:
                file.write(b"\nSIMULATED SOURCE MODIFICATION")

        return original_verify(original_hashes)

    monkeypatch.setattr(
        integration,
        "_verify_source_hashes",
        modify_source_before_final_verification,
    )

    with pytest.raises(
        RealExcelIntegrationError,
        match="Original farmer Excel file was modified",
    ):

        integration.run_approved_export(
            approved_proposal_ids=approved_ids,
            output_path=catalogue_output,
            audit_output_path=audit_output,
            execution_summary_output_path=summary_output,
        )

    # Confirm the final integrity check was reached.
    assert verification_calls["count"] == 3

    # All three generated outputs must be removed.
    assert not catalogue_output.exists()
    assert not audit_output.exists()
    assert not summary_output.exists()

    # Confirm actual project input files remain unchanged.
    assert (
        integration._file_hash("input/product_catalogue.xlsx")
        == original_catalogue_hash
    )

    assert (
        integration._file_hash("input/farmer_extract.xlsx")
        == original_farmer_hash
    )

    print("Final integrity verification detected source modification!")
    print("Catalogue output cleanup passed!")
    print("Audit output cleanup passed!")
    print("Execution summary cleanup passed!")
    print("Real project input files remain unchanged!")

    print("\nFINAL SOURCE INTEGRITY FAILURE TEST PASSED!")


def test_update_execution_failure_preserves_original_files(
    tmp_path,
    monkeypatch,
):
    """
    Simulate an unexpected failure during approved update execution.

    Verify:
    1. Execution failure is detected.
    2. No export files are created.
    3. Original Excel files remain unchanged.
    4. The error is wrapped correctly.
    """

    print("\nTESTING UPDATE EXECUTION FAILURE RECOVERY")
    print("=" * 65)

    integration = RealExcelIntegration()

    # Prepare proposals and approved proposal IDs.
    approved_ids = _prepare_failure_recovery_test(
        integration
    )

    # Capture original input file hashes.
    original_hashes = _capture_original_file_hashes(
        integration
    )

    catalogue_output = (
        tmp_path / "execution_failure_catalogue.xlsx"
    )

    audit_output = (
        tmp_path / "execution_failure_audit.xlsx"
    )

    summary_output = (
        tmp_path / "execution_failure_summary.xlsx"
    )

    # Simulate an unexpected update execution failure.
    def simulate_execution_failure(**kwargs):

        raise RuntimeError(
            "Simulated update execution failure."
        )

    monkeypatch.setattr(
        integration.update_engine,
        "execute",
        simulate_execution_failure,
    )

    # Run the approved workflow and verify the exception.
    with pytest.raises(
        RealExcelIntegrationError,
        match="Approved export workflow failed: "
              "Simulated update execution failure",
    ):

        integration.run_approved_export(
            approved_proposal_ids=approved_ids,
            output_path=catalogue_output,
            audit_output_path=audit_output,
            execution_summary_output_path=summary_output,
        )

    # No output should be created because execution failed
    # before the export stage.
    assert not catalogue_output.exists()
    assert not audit_output.exists()
    assert not summary_output.exists()

    # Verify original input files remain unchanged.
    _assert_original_files_unchanged(
        integration,
        original_hashes,
    )

    print("Update execution failure detected!")
    print("No incomplete export files created!")
    print("Original catalogue file unchanged!")
    print("Original farmer file unchanged!")

    print(
        "\nUPDATE EXECUTION FAILURE RECOVERY PASSED!"
    )



def test_unexpected_validator_exception_removes_catalogue_export(
    tmp_path,
    monkeypatch,
):
    """
    Simulate an unexpected exception inside the workbook validator.

    Verify that the exported catalogue is removed and
    original input files remain unchanged.
    """

    print("\nTESTING UNEXPECTED VALIDATOR EXCEPTION")
    print("=" * 65)

    integration = RealExcelIntegration()

    approved_ids = _prepare_failure_recovery_test(
        integration
    )

    original_hashes = _capture_original_file_hashes(
        integration
    )

    catalogue_output = (
        tmp_path / "validator_exception_catalogue.xlsx"
    )

    audit_output = (
        tmp_path / "validator_exception_audit.xlsx"
    )

    summary_output = (
        tmp_path / "validator_exception_summary.xlsx"
    )

    def simulate_validator_exception(**kwargs):
        raise RuntimeError(
            "Simulated unexpected validator exception."
        )

    monkeypatch.setattr(
        integration.update_validator,
        "validate_exported_workbook",
        simulate_validator_exception,
    )

    with pytest.raises(
        RealExcelIntegrationError,
        match="Approved export workflow failed: "
              "Simulated unexpected validator exception",
    ):

        integration.run_approved_export(
            approved_proposal_ids=approved_ids,
            output_path=catalogue_output,
            audit_output_path=audit_output,
            execution_summary_output_path=summary_output,
        )

    # Catalogue export must be cleaned up.
    assert not catalogue_output.exists()

    # Later export stages must not execute.
    assert not audit_output.exists()
    assert not summary_output.exists()

    # Original files must remain unchanged.
    _assert_original_files_unchanged(
        integration,
        original_hashes,
    )

    print("Unexpected validator exception detected!")
    print("Catalogue export cleanup passed!")
    print("Audit and summary absence checks passed!")
    print("Original files remain unchanged!")

    print("\nVALIDATOR EXCEPTION RECOVERY PASSED!")


# =================================================
# MAIN
# =================================================

if __name__ == "__main__":

    raise SystemExit(
        pytest.main(["-v", __file__])
    )
