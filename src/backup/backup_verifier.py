
"""
Independent Backup Verification

Module 15.3.4: Backup Verification

Features:
- Reads backup metadata
- Verifies backup file existence
- Recalculates SHA-256 hashes
- Checks file sizes
- Detects corrupted files
- Detects missing files
- Generates verification reports
"""

import json

from pathlib import Path

from src.backup.integrity_checker import (
    FileIntegrityChecker,
    BackupIntegrityError,
)


class BackupVerificationError(Exception):
    """Raised when backup verification cannot be completed."""


class BackupVerifier:
    """Verify backup files against saved metadata."""

    def __init__(self, chunk_size: int = 1024 * 1024):
        self.integrity_checker = FileIntegrityChecker(
            chunk_size=chunk_size
        )

    def verify_backup(
        self,
        backup_directory: str | Path,
    ) -> dict:
        """
        Verify every backup file against backup_metadata.json.

        The original input files are not required.
        """

        directory = Path(backup_directory).resolve()

        if not directory.exists():
            raise BackupVerificationError(
                f"Backup directory does not exist: {directory}"
            )

        if not directory.is_dir():
            raise BackupVerificationError(
                f"Backup path is not a directory: {directory}"
            )

        metadata_path = directory / "backup_metadata.json"

        if not metadata_path.is_file():
            raise BackupVerificationError(
                f"Backup metadata file is missing: {metadata_path}"
            )

        # Load and validate JSON.
        try:
            with metadata_path.open(
                "r",
                encoding="utf-8",
            ) as file:
                metadata = json.load(file)

        except (OSError, json.JSONDecodeError) as exc:
            raise BackupVerificationError(
                f"Unable to read backup metadata: {exc}"
            ) from exc

        if not isinstance(metadata, dict):
            raise BackupVerificationError(
                "Backup metadata must contain a JSON object."
            )

        if metadata.get("metadata_version") != "1.0":
            raise BackupVerificationError(
                "Unsupported backup metadata version."
            )

        if metadata.get("backup_status") != "VERIFIED":
            raise BackupVerificationError(
                "Backup metadata does not have VERIFIED status."
            )

        files = metadata.get("files")

        if not isinstance(files, list) or not files:
            raise BackupVerificationError(
                "Backup metadata contains no file records."
            )

        if metadata.get("total_files") != len(files):
            raise BackupVerificationError(
                "Metadata total_files does not match file records."
            )

        # Validate the metadata's recorded directory.
        recorded_directory = Path(
            metadata.get("backup_directory", "")
        ).resolve()

        if recorded_directory != directory:
            raise BackupVerificationError(
                "Backup directory does not match metadata."
            )

        results = []

        for item in files:
            results.append(
                self._verify_file_record(
                    item,
                    directory,
                )
            )

        verified_files = sum(
            result["status"] == "VERIFIED"
            for result in results
        )

        failed_files = len(results) - verified_files

        overall_status = (
            "VERIFIED"
            if failed_files == 0
            else "FAILED"
        )

        return {
            "status": overall_status,
            "backup_directory": directory,
            "metadata_path": metadata_path,
            "total_files": len(results),
            "verified_files": verified_files,
            "failed_files": failed_files,
            "results": results,
        }

    def _verify_file_record(
        self,
        item: dict,
        backup_directory: Path,
    ) -> dict:
        """Verify one file using its metadata record."""

        if not isinstance(item, dict):
            return {
                "filename": "UNKNOWN",
                "status": "FAILED",
                "reason": "Invalid file metadata record.",
            }

        filename = item.get(
            "backup_filename",
            "UNKNOWN",
        )

        try:
            if not isinstance(filename, str) or not filename:
                raise ValueError(
                    "Invalid backup filename."
                )

            backup_path = Path(filename)

            # Only accept a simple filename inside the backup directory.
            if (
                backup_path.is_absolute()
                or backup_path.name != filename
                or filename in {".", ".."}
            ):
                raise ValueError(
                    "Unsafe backup filename in metadata."
                )

            backup_path = (
                backup_directory / backup_path
            ).resolve()

            try:
                backup_path.relative_to(backup_directory)
            except ValueError as exc:
                raise ValueError(
                    "Backup file is outside the backup directory."
                ) from exc

            if not backup_path.is_file():
                raise FileNotFoundError(
                    f"Backup file is missing: {filename}"
                )

            expected_size = item.get(
                "backup_size_bytes"
            )

            if (
                not isinstance(expected_size, int)
                or isinstance(expected_size, bool)
                or expected_size < 0
            ):
                raise ValueError(
                    "Invalid expected file size in metadata."
                )

            actual_size = backup_path.stat().st_size

            if actual_size != expected_size:
                return {
                    "filename": filename,
                    "status": "FAILED",
                    "reason": "File size mismatch.",
                    "expected_size_bytes": expected_size,
                    "actual_size_bytes": actual_size,
                }

            expected_hash = item.get("sha256")

            if (
                not isinstance(expected_hash, str)
                or len(expected_hash) != 64
                or any(
                    character not in "0123456789abcdef"
                    for character in expected_hash
                )
            ):
                raise ValueError(
                    "Invalid SHA-256 hash in metadata."
                )

            actual_hash = (
                self.integrity_checker.calculate_sha256(
                    backup_path
                )
            )

            if actual_hash != expected_hash:
                return {
                    "filename": filename,
                    "status": "FAILED",
                    "reason": "SHA-256 hash mismatch.",
                    "expected_hash": expected_hash,
                    "actual_hash": actual_hash,
                }

            return {
                "filename": filename,
                "status": "VERIFIED",
                "reason": "File integrity verified.",
                "size_bytes": actual_size,
                "sha256": actual_hash,
            }

        except (
            OSError,
            ValueError,
            BackupIntegrityError,
        ) as exc:
            return {
                "filename": filename,
                "status": "FAILED",
                "reason": str(exc),
            }
