
"""
Backup Verifier Automated Tests

Module 15.3.4: Backup Verification
"""

import json

import pytest

from src.backup import (
    BackupManager,
    FileIntegrityChecker,
    BackupMetadataManager,
    BackupVerifier,
    BackupVerificationError,
)


@pytest.fixture
def verified_backup(tmp_path):
    """Create a valid backup with metadata for testing."""

    input_dir = tmp_path / "input"
    input_dir.mkdir()

    catalogue = input_dir / "product_catalogue.xlsx"
    farmer = input_dir / "farmer_extract.xlsx"

    catalogue.write_bytes(b"catalogue test content")
    farmer.write_bytes(b"farmer extract test content")

    backup_manager = BackupManager(
        tmp_path / "backups"
    )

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
        "backup_dir": backup_result["backup_directory"],
        "backup_result": backup_result,
        "metadata": metadata,
        "catalogue_backup": backup_result["catalogue_backup"],
        "farmer_backup": backup_result["farmer_backup"],
        "verifier": BackupVerifier(),
    }


def test_backup_verification_success(verified_backup):
    """Verify a valid backup successfully."""

    env = verified_backup

    result = env["verifier"].verify_backup(
        env["backup_dir"]
    )

    assert result["status"] == "VERIFIED"
    assert result["total_files"] == 2
    assert result["verified_files"] == 2
    assert result["failed_files"] == 0


def test_backup_verification_checks_each_file(verified_backup):
    """Verify individual backup file results."""

    env = verified_backup

    result = env["verifier"].verify_backup(
        env["backup_dir"]
    )

    assert all(
        item["status"] == "VERIFIED"
        for item in result["results"]
    )


def test_backup_verification_detects_missing_file(
    verified_backup,
):
    """Detect a missing backup file."""

    env = verified_backup

    env["catalogue_backup"].unlink()

    result = env["verifier"].verify_backup(
        env["backup_dir"]
    )

    assert result["status"] == "FAILED"
    assert result["verified_files"] == 1
    assert result["failed_files"] == 1

    failed_result = next(
        item
        for item in result["results"]
        if item["filename"] == "product_catalogue.xlsx"
    )

    assert failed_result["status"] == "FAILED"
    assert "missing" in failed_result["reason"].lower()


def test_backup_verification_detects_corrupted_file(
    verified_backup,
):
    """Detect corruption even when file size remains unchanged."""

    env = verified_backup

    backup_file = env["catalogue_backup"]

    original_content = backup_file.read_bytes()

    corrupted_content = (
        b"X" + original_content[1:]
    )

    assert len(corrupted_content) == len(original_content)

    backup_file.write_bytes(corrupted_content)

    result = env["verifier"].verify_backup(
        env["backup_dir"]
    )

    assert result["status"] == "FAILED"
    assert result["failed_files"] == 1

    failed_result = next(
        item
        for item in result["results"]
        if item["filename"] == "product_catalogue.xlsx"
    )

    assert failed_result["reason"] == "SHA-256 hash mismatch."


def test_backup_verification_detects_size_mismatch(
    verified_backup,
):
    """Detect changes in backup file size."""

    env = verified_backup

    env["catalogue_backup"].write_bytes(
        b"modified file with a different size"
    )

    result = env["verifier"].verify_backup(
        env["backup_dir"]
    )

    assert result["status"] == "FAILED"

    failed_result = next(
        item
        for item in result["results"]
        if item["filename"] == "product_catalogue.xlsx"
    )

    assert failed_result["reason"] == "File size mismatch."


def test_backup_verification_detects_incorrect_hash(
    verified_backup,
):
    """Detect an incorrect hash stored in metadata."""

    env = verified_backup

    metadata_path = (
        env["backup_dir"] / "backup_metadata.json"
    )

    metadata = json.loads(
        metadata_path.read_text(encoding="utf-8")
    )

    metadata["files"][0]["sha256"] = "0" * 64

    metadata_path.write_text(
        json.dumps(metadata, indent=4),
        encoding="utf-8",
    )

    result = env["verifier"].verify_backup(
        env["backup_dir"]
    )

    assert result["status"] == "FAILED"
    assert result["failed_files"] == 1


def test_backup_verification_rejects_missing_directory(
    verified_backup,
    tmp_path,
):
    """Reject a nonexistent backup directory."""

    missing_dir = tmp_path / "missing_backup"

    with pytest.raises(BackupVerificationError):
        verified_backup["verifier"].verify_backup(
            missing_dir
        )


def test_backup_verification_rejects_missing_metadata(
    verified_backup,
):
    """Reject a backup directory without metadata."""

    env = verified_backup

    metadata_path = (
        env["backup_dir"] / "backup_metadata.json"
    )

    metadata_path.unlink()

    with pytest.raises(BackupVerificationError):
        env["verifier"].verify_backup(
            env["backup_dir"]
        )


def test_backup_verification_rejects_invalid_json(
    verified_backup,
):
    """Reject corrupted JSON metadata."""

    env = verified_backup

    metadata_path = (
        env["backup_dir"] / "backup_metadata.json"
    )

    metadata_path.write_text(
        "{ invalid json content",
        encoding="utf-8",
    )

    with pytest.raises(BackupVerificationError):
        env["verifier"].verify_backup(
            env["backup_dir"]
        )


def test_backup_verification_rejects_unsupported_version(
    verified_backup,
):
    """Reject unsupported metadata versions."""

    env = verified_backup

    metadata_path = (
        env["backup_dir"] / "backup_metadata.json"
    )

    metadata = json.loads(
        metadata_path.read_text(encoding="utf-8")
    )

    metadata["metadata_version"] = "99.0"

    metadata_path.write_text(
        json.dumps(metadata, indent=4),
        encoding="utf-8",
    )

    with pytest.raises(BackupVerificationError):
        env["verifier"].verify_backup(
            env["backup_dir"]
        )


def test_backup_verification_rejects_directory_mismatch(
    verified_backup,
):
    """Reject metadata referencing another backup directory."""

    env = verified_backup

    metadata_path = (
        env["backup_dir"] / "backup_metadata.json"
    )

    metadata = json.loads(
        metadata_path.read_text(encoding="utf-8")
    )

    metadata["backup_directory"] = str(
        env["backup_dir"].parent
    )

    metadata_path.write_text(
        json.dumps(metadata, indent=4),
        encoding="utf-8",
    )

    with pytest.raises(BackupVerificationError):
        env["verifier"].verify_backup(
            env["backup_dir"]
        )


def test_backup_verification_rejects_unsafe_filename(
    verified_backup,
):
    """Reject a filename attempting directory traversal."""

    env = verified_backup

    metadata_path = (
        env["backup_dir"] / "backup_metadata.json"
    )

    metadata = json.loads(
        metadata_path.read_text(encoding="utf-8")
    )

    metadata["files"][0]["backup_filename"] = "../outside.xlsx"

    metadata_path.write_text(
        json.dumps(metadata, indent=4),
        encoding="utf-8",
    )

    result = env["verifier"].verify_backup(
        env["backup_dir"]
    )

    assert result["status"] == "FAILED"
    assert result["failed_files"] == 1

    failed_result = next(
        item
        for item in result["results"]
        if item["filename"] == "../outside.xlsx"
    )

    assert failed_result["status"] == "FAILED"
    assert "unsafe" in failed_result["reason"].lower()


def test_backup_verification_rejects_invalid_hash_format(
    verified_backup,
):
    """Reject malformed SHA-256 values in metadata."""

    env = verified_backup

    metadata_path = (
        env["backup_dir"] / "backup_metadata.json"
    )

    metadata = json.loads(
        metadata_path.read_text(encoding="utf-8")
    )

    metadata["files"][0]["sha256"] = "invalid-hash"

    metadata_path.write_text(
        json.dumps(metadata, indent=4),
        encoding="utf-8",
    )

    result = env["verifier"].verify_backup(
        env["backup_dir"]
    )

    assert result["status"] == "FAILED"
    assert result["failed_files"] == 1

    failed_result = next(
        item
        for item in result["results"]
        if item["filename"] == "product_catalogue.xlsx"
    )

    assert "invalid sha-256" in failed_result["reason"].lower()


def test_backup_verification_rejects_unverified_metadata(
    verified_backup,
):
    """Reject metadata that does not have VERIFIED status."""

    env = verified_backup

    metadata_path = (
        env["backup_dir"] / "backup_metadata.json"
    )

    metadata = json.loads(
        metadata_path.read_text(encoding="utf-8")
    )

    metadata["backup_status"] = "FAILED"

    metadata_path.write_text(
        json.dumps(metadata, indent=4),
        encoding="utf-8",
    )

    with pytest.raises(BackupVerificationError):
        env["verifier"].verify_backup(
            env["backup_dir"]
        )
