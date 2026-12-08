import pandas as pd
import pytest

from src.reporting.execution_summary import (
    ExecutionSummary,
    ExecutionSummaryError,
)


@pytest.fixture
def sample_workflow():

    catalogue_raw = pd.DataFrame({
        "product_id": [1, 2, 3],
    })

    farmer_raw = pd.DataFrame({
        "product_name": ["Milk", "Palak"],
    })

    catalogue_clean = catalogue_raw.copy()
    farmer_clean = farmer_raw.copy()

    matching_results = {
        "exact_results": pd.DataFrame({
            "farmer_product_name": ["Palak"],
        }),
        "summary": {
            "total_farmer_products": 2,
            "exact_matches": 1,
            "unmatched": 1,
            "ambiguous": 0,
            "variant_review": 0,
            "unit_mismatch": 0,
        },
    }

    proposals = pd.DataFrame({
        "proposal_id": ["STOCK-1"],
        "proposal_type": ["STOCK"],
        "validation_status": ["READY_FOR_REVIEW"],
        "approval_status": ["PENDING"],
    })

    proposal_summary = {
        "total_proposals": 1,
        "price_proposals": 0,
        "stock_proposals": 1,
        "ready_for_review": 1,
        "blocked": 0,
        "pending_approval": 1,
    }

    update_result = {
        "transaction_id": "TXN-001",
        "execution_results": [
            {
                "proposal_id": "STOCK-1",
                "status": "SKIPPED",
            },
        ],
        "audit_summary": {
            "total_events": 2,
        },
        "transaction_result": "COMPLETED",
        "original_catalogue_unchanged": True,
    }

    return {
        "catalogue_raw": catalogue_raw,
        "farmer_raw": farmer_raw,
        "catalogue_clean": catalogue_clean,
        "farmer_clean": farmer_clean,
        "matching_results": matching_results,
        "proposals": proposals,
        "proposal_summary": proposal_summary,
        "update_result": update_result,
        "catalogue_file_unchanged": True,
        "farmer_file_unchanged": True,
    }


def test_build_dry_run_summary(sample_workflow):

    generator = ExecutionSummary()

    summary = generator.build_summary(
        sample_workflow
    )

    assert summary["workflow_type"] == "DRY_RUN"
    assert summary["workflow_status"] == "SUCCESS"

    assert summary["ingestion"]["catalogue_rows"] == 3
    assert summary["ingestion"]["farmer_rows"] == 2

    assert summary["preprocessing"]["clean_catalogue_rows"] == 3
    assert summary["preprocessing"]["clean_farmer_rows"] == 2

    assert summary["matching"]["exact_matches"] == 1

    assert summary["proposals"]["total_proposals"] == 1
    assert summary["proposals"]["stock_proposals"] == 1

    assert summary["execution"]["skipped"] == 1
    assert summary["execution"]["applied"] == 0

    assert summary["approval"]["status"] == "NOT_PERFORMED"


def test_execution_statistics(sample_workflow):

    sample_workflow["update_result"]["execution_results"] = [
        {"proposal_id": "P-1", "status": "SKIPPED"},
        {"proposal_id": "P-2", "status": "APPLIED"},
        {"proposal_id": "P-3", "status": "REJECTED"},
        {"proposal_id": "P-4", "status": "FAILED"},
    ]

    generator = ExecutionSummary()

    with pytest.raises(ExecutionSummaryError):
        generator.build_summary(sample_workflow)


def test_approved_export_summary(sample_workflow):

    generator = ExecutionSummary()

    sample_workflow["update_result"]["execution_results"] = [
        {"proposal_id": "STOCK-1", "status": "APPLIED"},
    ]

    approval_summary = {
        "total_proposals": 1,
        "ready_for_review": 1,
        "blocked": 0,
        "pending": 0,
        "approved": 1,
        "rejected": 0,
    }

    summary = generator.build_summary(
        workflow=sample_workflow,
        workflow_type="APPROVED_EXPORT",
        approval_summary=approval_summary,
        export_result={"status": "SUCCESS"},
        validation_result={"status": "PASSED"},
        audit_summary={"total_events": 4},
    )

    assert summary["workflow_status"] == "SUCCESS"
    assert summary["execution"]["applied"] == 1
    assert summary["approval"]["approved"] == 1
    assert summary["export"]["status"] == "SUCCESS"
    assert summary["export_validation"]["status"] == "PASSED"
    assert summary["audit"]["total_events"] == 4


def test_dry_run_rejects_applied_updates(sample_workflow):

    sample_workflow["update_result"]["execution_results"] = [
        {"proposal_id": "STOCK-1", "status": "APPLIED"},
    ]

    generator = ExecutionSummary()

    with pytest.raises(
        ExecutionSummaryError,
        match="Dry-run summary cannot contain applied updates",
    ):
        generator.build_summary(sample_workflow)


def test_integrity_failure_changes_workflow_status(sample_workflow):

    sample_workflow["catalogue_file_unchanged"] = False

    generator = ExecutionSummary()

    summary = generator.build_summary(
        sample_workflow
    )

    assert summary["workflow_status"] == "FAILED"
    assert summary["integrity"]["catalogue_file_unchanged"] is False


def test_dataframe_generation(sample_workflow):

    generator = ExecutionSummary()

    summary = generator.build_summary(
        sample_workflow
    )

    dataframe = generator.to_dataframe(summary)

    assert isinstance(dataframe, pd.DataFrame)

    assert list(dataframe.columns) == [
        "section",
        "metric",
        "value",
    ]

    assert "workflow_status" in dataframe["metric"].values
    assert "exact_matches" in dataframe["metric"].values


def test_invalid_workflow_rejected():

    generator = ExecutionSummary()

    with pytest.raises(ExecutionSummaryError):
        generator.build_summary({})


def test_existing_export_is_not_overwritten(
    sample_workflow,
    tmp_path,
):

    generator = ExecutionSummary()

    summary = generator.build_summary(
        sample_workflow
    )

    output_path = tmp_path / "execution_summary.xlsx"

    output_path.write_text(
        "Existing file",
        encoding="utf-8",
    )

    with pytest.raises(
        ExecutionSummaryError,
        match="already exists",
    ):
        generator.export_summary(
            summary,
            output_path,
        )

    assert output_path.read_text(
        encoding="utf-8"
    ) == "Existing file"


def test_export_summary(sample_workflow, tmp_path):

    generator = ExecutionSummary()

    summary = generator.build_summary(
        sample_workflow
    )

    output_path = tmp_path / "execution_summary.xlsx"

    result = generator.export_summary(
        summary,
        output_path,
    )

    assert result["status"] == "SUCCESS"
    assert result["total_sheets"] == 1
    assert output_path.exists()

    exported = pd.read_excel(
        output_path,
        sheet_name="Execution Summary",
    )

    assert "workflow_status" in exported["metric"].values