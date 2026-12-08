
"""
Backup Metadata Automated Tests

Module 15.3.3: Backup Metadata Generation and Validation
"""

import json

from datetime import datetime, timezone
from pathlib import Path

import pytest

from src.backup import (
    BackupManager,
    FileIntegrityChecker,
    BackupMetadataManager,
    BackupMetadataError,
)


@pytest.fixture
def backup_environment(tmp_path):
    """Create temporary original files and verified backups."""

    original_dir = tmp_path / "input"
    backup_dir = tmp_path / "backups" / "backup_test"

    original_dir.mkdir(parents=True)
    backup_dir.mkdir(parents=True)

    catalogue = original_dir / "product_catalogue.xlsx"
    farmer = original_dir / "farmer_extract.xlsx"

    catalogue.write_bytes(b"test catalogue content")
    farmer.write_bytes(b"test farmer extract content")

    manager = BackupManager(backup_dir.parent)

    backup_result = manager.create_input_backups(
        catalogue,
        farmer,
    )

    checker = FileIntegrityChecker()

    integrity_result = checker.verify_multiple_files(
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

    return {
        "catalogue": catalogue,
        "farmer": farmer,
        "backup_result": backup_result,
        "integrity_result": integrity_result,
        "backup_dir": backup_result["backup_directory"],
        "metadata_manager": BackupMetadataManager(),
    }


def test_metadata_generation_success(backup_environment):
    """Verify metadata is generated successfully."""

    env = backup_environment

    metadata = env["metadata_manager"].create_metadata(
        env["backup_result"],
        env["integrity_result"],
    )

    assert metadata["backup_status"] == "VERIFIED"
    assert metadata["total_files"] == 2
    assert metadata["verified_files"] == 2
    assert metadata["failed_files"] == 0


def test_metadata_contains_correct_filenames(backup_environment):
    """Verify original and backup filenames are recorded."""

    env = backup_environment

    metadata = env["metadata_manager"].create_metadata(
        env["backup_result"],
        env["integrity_result"],
    )

    filenames = {
        item["original_filename"]
        for item in metadata["files"]
    }

    assert filenames == {
        "product_catalogue.xlsx",
        "farmer_extract.xlsx",
    }


def test_metadata_contains_correct_file_sizes(backup_environment):
    """Verify original and backup file sizes are recorded."""

    env = backup_environment

    metadata = env["metadata_manager"].create_metadata(
        env["backup_result"],
        env["integrity_result"],
    )

    for item in metadata["files"]:
        assert item["original_size_bytes"] > 0

        assert (
            item["original_size_bytes"]
            == item["backup_size_bytes"]
        )


def test_metadata_contains_sha256_hashes(backup_environment):
    """Verify SHA-256 hashes are recorded."""

    env = backup_environment

    metadata = env["metadata_manager"].create_metadata(
        env["backup_result"],
        env["integrity_result"],
    )

    for item in metadata["files"]:
        assert len(item["sha256"]) == 64

        assert all(
            character in "0123456789abcdef"
            for character in item["sha256"]
        )


def test_metadata_timestamp_is_utc(backup_environment):
    """Verify metadata timestamp uses UTC."""

    env = backup_environment

    metadata = env["metadata_manager"].create_metadata(
        env["backup_result"],
        env["integrity_result"],
    )

    timestamp = datetime.fromisoformat(
        metadata["created_at"]
    )

    assert timestamp.tzinfo is not None
    assert timestamp.utcoffset().total_seconds() == 0


def test_metadata_rejects_unverified_backups(backup_environment):
    """Ensure unverified backups cannot generate metadata."""

    env = backup_environment

    integrity_result = dict(env["integrity_result"])
    integrity_result["status"] = "FAILED"

    with pytest.raises(BackupMetadataError):
        env["metadata_manager"].create_metadata(
            env["backup_result"],
            integrity_result,
        )


def test_metadata_rejects_missing_backup_file(backup_environment):
    """Ensure missing backup files are detected."""

    env = backup_environment

    backup_file = env["backup_result"]["catalogue_backup"]
    backup_file.unlink()

    with pytest.raises(BackupMetadataError):
        env["metadata_manager"].create_metadata(
            env["backup_result"],
            env["integrity_result"],
        )


def test_metadata_rejects_file_size_mismatch(backup_environment):
    """Ensure changed backup file sizes are detected."""

    env = backup_environment

    backup_file = env["backup_result"]["catalogue_backup"]

    backup_file.write_bytes(
        b"modified backup with a different size"
    )

    with pytest.raises(BackupMetadataError):
        env["metadata_manager"].create_metadata(
            env["backup_result"],
            env["integrity_result"],
        )


def test_metadata_json_export_success(backup_environment):
    """Verify metadata is exported as readable JSON."""

    env = backup_environment

    metadata = env["metadata_manager"].create_metadata(
        env["backup_result"],
        env["integrity_result"],
    )

    metadata_path = env["metadata_manager"].export_metadata(
        metadata,
        env["backup_dir"],
    )

    assert metadata_path.is_file()
    assert metadata_path.name == "backup_metadata.json"

    exported_data = json.loads(
        metadata_path.read_text(encoding="utf-8")
    )

    assert exported_data["backup_status"] == "VERIFIED"
    assert exported_data["total_files"] == 2


def test_metadata_export_rejects_unverified_status(backup_environment):
    """Ensure unverified metadata cannot be exported."""

    env = backup_environment

    metadata = {
        "backup_status": "FAILED",
    }

    with pytest.raises(BackupMetadataError):
        env["metadata_manager"].export_metadata(
            metadata,
            env["backup_dir"],
        )


def test_metadata_export_prevents_overwriting(backup_environment):
    """Ensure an existing metadata file is not overwritten."""

    env = backup_environment

    metadata = env["metadata_manager"].create_metadata(
        env["backup_result"],
        env["integrity_result"],
    )

    manager = env["metadata_manager"]

    metadata_path = manager.export_metadata(
        metadata,
        env["backup_dir"],
    )

    original_content = metadata_path.read_text(
        encoding="utf-8"
    )

    with pytest.raises(BackupMetadataError):
        manager.export_metadata(
            metadata,
            env["backup_dir"],
        )

    assert metadata_path.read_text(
        encoding="utf-8"
    ) == original_content


def test_metadata_export_rejects_missing_directory(
    backup_environment,
    tmp_path,
):
    """Ensure metadata cannot be exported to a missing directory."""

    env = backup_environment

    metadata = env["metadata_manager"].create_metadata(
        env["backup_result"],
        env["integrity_result"],
    )

    missing_dir = tmp_path / "missing_backup_directory"

    with pytest.raises(BackupMetadataError):
        env["metadata_manager"].export_metadata(
            metadata,
            missing_dir,
        )


def test_metadata_rejects_empty_integrity_results(backup_environment):
    """Ensure empty integrity results are rejected."""

    env = backup_environment

    integrity_result = {
        "status": "VERIFIED",
        "total_files": 0,
        "verified_files": 0,
        "failed_files": 0,
        "results": [],
    }

    with pytest.raises(BackupMetadataError):
        env["metadata_manager"].create_metadata(
            env["backup_result"],
            integrity_result,
        )


def test_metadata_rejects_invalid_backup_result(backup_environment):
    """Ensure invalid backup result input is rejected."""

    env = backup_environment

    with pytest.raises(BackupMetadataError):
        env["metadata_manager"].create_metadata(
            None,
            env["integrity_result"],
        )
