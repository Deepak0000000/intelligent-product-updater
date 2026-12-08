
"""
Backup Recovery Automated Tests

Module 15.3.5: Recovery from Backup
"""
from pathlib import Path
import pytest

from src.backup import (
    BackupManager,
    FileIntegrityChecker,
    BackupMetadataManager,
    RecoveryManager,
    RecoveryError,
)


@pytest.fixture
def recovery_environment(tmp_path):
    """Create temporary input files and a verified backup."""

    input_dir = tmp_path / "input"
    backup_root = tmp_path / "backups"
    recovery_root = tmp_path / "recovery"

    input_dir.mkdir()

    catalogue = input_dir / "product_catalogue.xlsx"
    farmer = input_dir / "farmer_extract.xlsx"

    catalogue.write_bytes(b"original catalogue content")
    farmer.write_bytes(b"original farmer content")

    backup_manager = BackupManager(backup_root)

    backup_result = backup_manager.create_input_backups(
        catalogue,
        farmer,
    )

    integrity_checker = FileIntegrityChecker()

    integrity_result = integrity_checker.verify_multiple_files(
        [
            (
                catalogue,
                backup_result["catalogue_backup"],
            ),
            (
                farmer,
                backup_result["farmer_backup"],
            ),
        ]
    )

    metadata_manager = BackupMetadataManager()

    metadata = metadata_manager.create_metadata(
        backup_result,
        integrity_result,
    )

    metadata_manager.export_metadata(
        metadata,
        backup_result["backup_directory"],
    )

    return {
        "input_dir": input_dir,
        "catalogue": catalogue,
        "farmer": farmer,
        "backup_dir": backup_result["backup_directory"],
        "recovery_dir": recovery_root,
        "manager": RecoveryManager(recovery_root),
    }


def test_recovery_requires_explicit_confirmation(
    recovery_environment,
):
    """Recovery must not execute without authorization."""

    env = recovery_environment

    with pytest.raises(RecoveryError):
        env["manager"].restore_backup(
            env["backup_dir"],
            env["input_dir"],
        )


def test_recovery_restores_missing_files(
    recovery_environment,
):
    """Restore input files that are missing."""

    env = recovery_environment

    env["catalogue"].unlink()
    env["farmer"].unlink()

    result = env["manager"].restore_backup(
        env["backup_dir"],
        env["input_dir"],
        confirm=True,
    )

    assert result["status"] == "SUCCESS"
    assert result["restored_files"] == 2

    assert env["catalogue"].read_bytes() == (
        b"original catalogue content"
    )

    assert env["farmer"].read_bytes() == (
        b"original farmer content"
    )


def test_recovery_replaces_modified_files(
    recovery_environment,
):
    """Restore original contents over modified files."""

    env = recovery_environment

    env["catalogue"].write_bytes(
        b"modified catalogue"
    )

    env["farmer"].write_bytes(
        b"modified farmer"
    )

    result = env["manager"].restore_backup(
        env["backup_dir"],
        env["input_dir"],
        confirm=True,
    )

    assert result["status"] == "SUCCESS"

    assert env["catalogue"].read_bytes() == (
        b"original catalogue content"
    )

    assert env["farmer"].read_bytes() == (
        b"original farmer content"
    )


def test_recovery_creates_existing_file_copies(
    recovery_environment,
):
    """Existing files must be copied before replacement."""

    env = recovery_environment

    result = env["manager"].restore_backup(
        env["backup_dir"],
        env["input_dir"],
        confirm=True,
    )

    assert result["existing_files_backed_up"] == 2

    recovery_copy_dir = (
        result["recovery_directory"] / "existing_files"
    )

    assert (
        recovery_copy_dir / "product_catalogue.xlsx"
    ).is_file()

    assert (
        recovery_copy_dir / "farmer_extract.xlsx"
    ).is_file()


def test_recovery_verifies_restored_file_hashes(
    recovery_environment,
):
    """Verify restored files against backup metadata hashes."""

    env = recovery_environment

    result = env["manager"].restore_backup(
        env["backup_dir"],
        env["input_dir"],
        confirm=True,
    )

    checker = FileIntegrityChecker()

    for item in result["results"]:
        restored_hash = checker.calculate_sha256(
            item["destination"]
        )

        assert restored_hash == item["sha256"]


def test_recovery_rejects_corrupted_backup(
    recovery_environment,
):
    """Corrupted backups must never be restored."""

    env = recovery_environment

    backup_file = (
        env["backup_dir"] / "product_catalogue.xlsx"
    )

    backup_file.write_bytes(
        b"corrupted backup content"
    )

    with pytest.raises(RecoveryError):
        env["manager"].restore_backup(
            env["backup_dir"],
            env["input_dir"],
            confirm=True,
        )

    assert env["catalogue"].read_bytes() == (
        b"original catalogue content"
    )


def test_recovery_rejects_missing_backup_directory(
    recovery_environment,
    tmp_path,
):
    """Missing backup directories must be rejected."""

    env = recovery_environment

    with pytest.raises(RecoveryError):
        env["manager"].restore_backup(
            tmp_path / "missing",
            env["input_dir"],
            confirm=True,
        )


def test_recovery_rejects_same_backup_and_destination(
    recovery_environment,
):
    """Backup and destination must be separate directories."""

    env = recovery_environment

    with pytest.raises(RecoveryError):
        env["manager"].restore_backup(
            env["backup_dir"],
            env["backup_dir"],
            confirm=True,
        )


def test_recovery_rejects_destination_inside_backup(
    recovery_environment,
):
    """Destination cannot be inside the backup directory."""

    env = recovery_environment

    with pytest.raises(RecoveryError):
        env["manager"].restore_backup(
            env["backup_dir"],
            env["backup_dir"] / "restored",
            confirm=True,
        )


def test_recovery_rejects_backup_inside_destination(
    recovery_environment,
):
    """Backup cannot be inside the destination directory."""

    env = recovery_environment

    with pytest.raises(RecoveryError):
        env["manager"].restore_backup(
            env["backup_dir"],
            env["backup_dir"].parent,
            confirm=True,
        )


def test_recovery_preserves_existing_file_contents(
    recovery_environment,
):
    """Existing file contents are preserved in recovery copies."""

    env = recovery_environment

    env["catalogue"].write_bytes(
        b"important existing catalogue"
    )

    env["farmer"].write_bytes(
        b"important existing farmer"
    )

    result = env["manager"].restore_backup(
        env["backup_dir"],
        env["input_dir"],
        confirm=True,
    )

    copies_dir = (
        result["recovery_directory"] / "existing_files"
    )

    assert (
        copies_dir / "product_catalogue.xlsx"
    ).read_bytes() == b"important existing catalogue"

    assert (
        copies_dir / "farmer_extract.xlsx"
    ).read_bytes() == b"important existing farmer"


def test_recovery_rejects_unauthorized_confirmation(
    recovery_environment,
):
    """Only the literal boolean True authorizes recovery."""

    env = recovery_environment

    with pytest.raises(RecoveryError):
        env["manager"].restore_backup(
            env["backup_dir"],
            env["input_dir"],
            confirm=1,
        )


def test_recovery_does_not_modify_files_when_verification_fails(
    recovery_environment,
):
    """Failed verification must leave destination files unchanged."""

    env = recovery_environment

    original_catalogue = env["catalogue"].read_bytes()
    original_farmer = env["farmer"].read_bytes()

    backup_file = (
        env["backup_dir"] / "farmer_extract.xlsx"
    )

    backup_file.write_bytes(b"corrupted content")

    with pytest.raises(RecoveryError):
        env["manager"].restore_backup(
            env["backup_dir"],
            env["input_dir"],
            confirm=True,
        )

    assert env["catalogue"].read_bytes() == original_catalogue
    assert env["farmer"].read_bytes() == original_farmer


def test_recovery_reports_restored_filenames(
    recovery_environment,
):
    """Recovery result should list restored filenames."""

    env = recovery_environment

    result = env["manager"].restore_backup(
        env["backup_dir"],
        env["input_dir"],
        confirm=True,
    )

    restored_names = {
        item["filename"]
        for item in result["results"]
    }

    assert restored_names == {
        "product_catalogue.xlsx",
        "farmer_extract.xlsx",
    }


def test_recovery_rolls_back_when_second_file_restore_fails(
    recovery_environment,
    monkeypatch,
):
    """Previously restored files must be rolled back on failure."""

    env = recovery_environment

    # Change existing files so rollback can be verified.
    env["catalogue"].write_bytes(b"modified catalogue")
    env["farmer"].write_bytes(b"modified farmer")

    original_replace = Path.replace

    def simulate_restore_failure(self, target):
        if (
            self.parent.name == "restored_files"
            and self.name == "farmer_extract.xlsx"
        ):
            raise OSError("Simulated restoration failure")

        return original_replace(self, target)

    monkeypatch.setattr(
        Path,
        "replace",
        simulate_restore_failure,
    )

    with pytest.raises(RecoveryError):
        env["manager"].restore_backup(
            env["backup_dir"],
            env["input_dir"],
            confirm=True,
        )

    # Both files must retain their pre-recovery contents.
    assert env["catalogue"].read_bytes() == b"modified catalogue"
    assert env["farmer"].read_bytes() == b"modified farmer"


def test_recovery_removes_new_files_during_rollback(
    recovery_environment,
    monkeypatch,
):
    """Newly restored files must be removed if recovery fails."""

    env = recovery_environment

    env["catalogue"].unlink()
    env["farmer"].unlink()

    original_replace = Path.replace

    def simulate_restore_failure(self, target):
        if (
            self.parent.name == "restored_files"
            and self.name == "farmer_extract.xlsx"
        ):
            raise OSError("Simulated restoration failure")

        return original_replace(self, target)

    monkeypatch.setattr(
        Path,
        "replace",
        simulate_restore_failure,
    )

    with pytest.raises(RecoveryError):
        env["manager"].restore_backup(
            env["backup_dir"],
            env["input_dir"],
            confirm=True,
        )

    # Neither file existed before recovery.
    # Rollback must remove any partially restored files.
    assert not env["catalogue"].exists()
    assert not env["farmer"].exists()
