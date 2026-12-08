
import json
import shutil
from pathlib import Path
from types import SimpleNamespace

import pytest

from src import main as main_module


@pytest.fixture
def workflow_environment(tmp_path, monkeypatch):
    """Create an isolated environment for workflow tests."""

    catalogue_path = tmp_path / "product_catalogue.xlsx"
    farmer_path = tmp_path / "farmer_extract.xlsx"

    catalogue_path.write_bytes(b"fake catalogue workbook")
    farmer_path.write_bytes(b"fake farmer workbook")

    output_dir = tmp_path / "output"
    log_dir = tmp_path / "logs"
    backup_dir = tmp_path / "backups"

    settings = SimpleNamespace(
        environment="testing",
        debug=False,
        log_level="INFO",
        catalogue_path=catalogue_path,
        farmer_path=farmer_path,
        output_dir=output_dir,
        log_dir=log_dir,
        backup_dir=backup_dir,
        validate_input_files=lambda: None,
        validate_excel_workbooks=lambda: None,
        ensure_runtime_directories=lambda: (
            output_dir.mkdir(parents=True, exist_ok=True),
            log_dir.mkdir(parents=True, exist_ok=True),
            backup_dir.mkdir(parents=True, exist_ok=True),
        ),
    )

    monkeypatch.setattr(
        main_module,
        "load_settings",
        lambda: settings,
    )

    monkeypatch.setattr(
        main_module,
        "setup_logging",
        lambda **kwargs: None,
    )

    return SimpleNamespace(
        settings=settings,
        catalogue_path=catalogue_path,
        farmer_path=farmer_path,
        output_dir=output_dir,
        log_dir=log_dir,
        backup_dir=backup_dir,
    )


def install_successful_workflow_mocks(
    monkeypatch,
    environment,
):
    """Install mocks for a successful end-to-end workflow."""

    backup_directory = environment.backup_dir / "backup_test"
    backup_directory.mkdir(parents=True, exist_ok=True)

    catalogue_backup = backup_directory / "product_catalogue.xlsx"
    farmer_backup = backup_directory / "farmer_extract.xlsx"

    shutil.copy2(
        environment.catalogue_path,
        catalogue_backup,
    )

    shutil.copy2(
        environment.farmer_path,
        farmer_backup,
    )

    backup_result = {
        "status": "SUCCESS",
        "catalogue_backup": catalogue_backup,
        "farmer_backup": farmer_backup,
        "backup_directory": backup_directory,
        "files_backed_up": 2,
    }

    integrity_result = {
        "status": "VERIFIED",
        "total_files": 2,
        "verified_files": 2,
        "failed_files": 0,
        "results": [
            {
                "original_path": environment.catalogue_path,
                "backup_path": catalogue_backup,
                "original_hash": "catalogue_hash",
                "backup_hash": "catalogue_hash",
                "hashes_match": True,
                "status": "VERIFIED",
            },
            {
                "original_path": environment.farmer_path,
                "backup_path": farmer_backup,
                "original_hash": "farmer_hash",
                "backup_hash": "farmer_hash",
                "hashes_match": True,
                "status": "VERIFIED",
            },
        ],
    }

    backup_metadata = {
        "created_at": "2026-12-08T10:00:00Z",
        "total_files": 2,
        "verified_files": 2,
    }

    metadata_path = backup_directory / "backup_metadata.json"

    # ---------------------------------------------------------
    # Fake Backup Manager
    # ---------------------------------------------------------

    class FakeBackupManager:

        def __init__(self, backup_dir):
            assert Path(backup_dir) == environment.backup_dir

        def create_input_backups(
            self,
            catalogue_path,
            farmer_path,
        ):
            assert Path(catalogue_path) == environment.catalogue_path
            assert Path(farmer_path) == environment.farmer_path

            return backup_result

    # ---------------------------------------------------------
    # Fake Integrity Checker
    # ---------------------------------------------------------

    class FakeIntegrityChecker:

        def verify_multiple_files(self, file_pairs):

            assert len(file_pairs) == 2

            assert file_pairs[0] == (
                environment.catalogue_path,
                catalogue_backup,
            )

            assert file_pairs[1] == (
                environment.farmer_path,
                farmer_backup,
            )

            return integrity_result

    # ---------------------------------------------------------
    # Fake Metadata Manager
    # ---------------------------------------------------------

    class FakeMetadataManager:

        def create_metadata(
            self,
            backup_result,
            integrity_result,
        ):
            assert backup_result == backup_result_expected
            assert integrity_result == integrity_result_expected

            return backup_metadata

        def export_metadata(
            self,
            metadata,
            backup_directory,
        ):
            assert metadata == backup_metadata

            backup_directory = Path(backup_directory)

            assert backup_directory == (
                backup_result_expected["backup_directory"]
            )

            exported_path = backup_directory / "backup_metadata.json"

            exported_path.write_text(
                json.dumps(metadata),
                encoding="utf-8",
            )

            return exported_path

    backup_result_expected = backup_result
    integrity_result_expected = integrity_result

    # ---------------------------------------------------------
    # Fake Excel Integration
    # ---------------------------------------------------------

    class FakeIntegration:

        def __init__(
            self,
            catalogue_path,
            farmer_path,
        ):
            assert Path(catalogue_path) == environment.catalogue_path
            assert Path(farmer_path) == environment.farmer_path

        def run_with_execution_summary(self, output_path):

            output_path = Path(output_path)

            output_path.parent.mkdir(
                parents=True,
                exist_ok=True,
            )

            output_path.write_bytes(
                b"fake execution summary"
            )

            return {
                "execution_summary": {
                    "workflow_status": "COMPLETED",
                    "workflow_type": "DRY_RUN",
                },
                "matching_results": {
                    "summary": {
                        "total_products": 9,
                        "exact_matches": 1,
                        "unmatched": 4,
                    },
                },
                "proposal_summary": {
                    "total_proposals": 1,
                    "ready_for_review": 1,
                },
                "execution_summary_export": {
                    "status": "SUCCESS",
                },
            }

    # ---------------------------------------------------------
    # Install mocks
    # ---------------------------------------------------------

    monkeypatch.setattr(
        main_module,
        "BackupManager",
        FakeBackupManager,
    )

    monkeypatch.setattr(
        main_module,
        "FileIntegrityChecker",
        FakeIntegrityChecker,
    )

    monkeypatch.setattr(
        main_module,
        "BackupMetadataManager",
        FakeMetadataManager,
    )

    monkeypatch.setattr(
        main_module,
        "RealExcelIntegration",
        FakeIntegration,
    )

    return {
        "backup_result": backup_result,
        "integrity_result": integrity_result,
        "backup_metadata": backup_metadata,
        "metadata_path": metadata_path,
        "backup_directory": backup_directory,
    }


# =============================================================
# SUMMARY PATH TESTS
# =============================================================

def test_get_next_summary_path_returns_first_version(tmp_path):

    result = main_module.get_next_summary_path(tmp_path)

    assert result == tmp_path / "execution_summary_v1.xlsx"


def test_get_next_summary_path_preserves_existing_reports(tmp_path):

    first = tmp_path / "execution_summary_v1.xlsx"
    second = tmp_path / "execution_summary_v2.xlsx"

    first.write_bytes(b"first report")
    second.write_bytes(b"second report")

    result = main_module.get_next_summary_path(tmp_path)

    assert result == tmp_path / "execution_summary_v3.xlsx"

    assert first.read_bytes() == b"first report"
    assert second.read_bytes() == b"second report"


# =============================================================
# SUCCESSFUL WORKFLOW TESTS
# =============================================================

def test_main_workflow_completes_successfully(
    workflow_environment,
    monkeypatch,
):

    environment = workflow_environment

    mocks = install_successful_workflow_mocks(
        monkeypatch,
        environment,
    )

    result = main_module.run_end_to_end_workflow()

    assert result is not None

    assert result["execution_summary"]["workflow_status"] == "COMPLETED"

    assert result["backup_result"] == mocks["backup_result"]

    assert result["integrity_result"] == mocks["integrity_result"]

    assert result["backup_metadata"] == mocks["backup_metadata"]

    assert result["backup_metadata_path"] == mocks["metadata_path"]

    assert mocks["metadata_path"].exists()

    assert result["execution_id"]

    history_path = Path(result["execution_history_path"])

    assert history_path.exists()

    history = json.loads(
        history_path.read_text(encoding="utf-8")
    )

    assert history["status"] == "SUCCESS"


def test_successful_workflow_records_execution_history(
    workflow_environment,
    monkeypatch,
):

    environment = workflow_environment

    install_successful_workflow_mocks(
        monkeypatch,
        environment,
    )

    result = main_module.run_end_to_end_workflow()

    history_path = Path(result["execution_history_path"])

    assert history_path.exists()

    history = json.loads(
        history_path.read_text(encoding="utf-8")
    )

    assert history["execution_id"] == result["execution_id"]

    assert history["status"] == "SUCCESS"

    assert history["metrics"]["input_validation"] == "PASSED"

    assert history["metrics"]["workbook_validation"] == "PASSED"

    assert history["metrics"]["backup_status"] == "SUCCESS"

    assert history["metrics"]["integrity_status"] == "VERIFIED"


def test_successful_workflow_preserves_original_input_files(
    workflow_environment,
    monkeypatch,
):

    environment = workflow_environment

    original_catalogue = environment.catalogue_path.read_bytes()
    original_farmer = environment.farmer_path.read_bytes()

    install_successful_workflow_mocks(
        monkeypatch,
        environment,
    )

    main_module.run_end_to_end_workflow()

    assert environment.catalogue_path.read_bytes() == original_catalogue

    assert environment.farmer_path.read_bytes() == original_farmer


# =============================================================
# FAILURE AND RECOVERY TESTS
# =============================================================

def test_workflow_failure_records_execution_history(
    workflow_environment,
    monkeypatch,
):

    environment = workflow_environment

    install_successful_workflow_mocks(
        monkeypatch,
        environment,
    )

    class FailingIntegration:

        def __init__(self, catalogue_path, farmer_path):
            pass

        def run_with_execution_summary(self, output_path):
            raise RuntimeError("Simulated workflow failure")

    monkeypatch.setattr(
        main_module,
        "RealExcelIntegration",
        FailingIntegration,
    )

    with pytest.raises(
        RuntimeError,
        match="Simulated workflow failure",
    ):
        main_module.run_end_to_end_workflow()

    history_directory = environment.log_dir / "execution_history"

    history_files = list(history_directory.glob("*.json"))

    assert len(history_files) == 1

    history = json.loads(
        history_files[0].read_text(encoding="utf-8")
    )

    assert history["status"] == "FAILED"

    assert history["error"]


def test_workflow_stops_when_input_validation_fails(
    workflow_environment,
    monkeypatch,
):

    environment = workflow_environment

    def fail_validation():
        raise ValueError("Invalid input files")

    environment.settings.validate_input_files = fail_validation

    class UnexpectedBackupManager:

        def __init__(self, *args, **kwargs):
            pytest.fail("Backup manager should not be initialized")

    monkeypatch.setattr(
        main_module,
        "BackupManager",
        UnexpectedBackupManager,
    )

    with pytest.raises(
        ValueError,
        match="Invalid input files",
    ):
        main_module.run_end_to_end_workflow()

    history_directory = environment.log_dir / "execution_history"

    history_files = list(history_directory.glob("*.json"))

    assert len(history_files) == 1

    history = json.loads(
        history_files[0].read_text(encoding="utf-8")
    )

    assert history["status"] == "FAILED"

    assert history["metrics"].get("input_validation") != "PASSED"


def test_workflow_stops_when_backup_integrity_fails(
    workflow_environment,
    monkeypatch,
):

    environment = workflow_environment

    install_successful_workflow_mocks(
        monkeypatch,
        environment,
    )

    class FailedIntegrityChecker:

        def verify_multiple_files(self, file_pairs):

            return {
                "status": "FAILED",
                "total_files": 2,
                "verified_files": 1,
                "failed_files": 1,
                "results": [],
            }

    class UnexpectedIntegration:

        def __init__(self, *args, **kwargs):
            pytest.fail(
                "Excel integration must not run after integrity failure"
            )

    monkeypatch.setattr(
        main_module,
        "FileIntegrityChecker",
        FailedIntegrityChecker,
    )

    monkeypatch.setattr(
        main_module,
        "RealExcelIntegration",
        UnexpectedIntegration,
    )

    with pytest.raises(
        Exception,
        match="Input backup integrity verification failed",
    ):
        main_module.run_end_to_end_workflow()

    history_directory = environment.log_dir / "execution_history"

    history_files = list(history_directory.glob("*.json"))

    assert len(history_files) == 1

    history = json.loads(
        history_files[0].read_text(encoding="utf-8")
    )

    assert history["status"] == "FAILED"
