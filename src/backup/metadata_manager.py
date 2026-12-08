
"""
Backup Metadata Manager

Module 15.3.3: Backup Metadata and Timestamps

Features:
- Backup metadata generation
- UTC timestamps
- Original and backup file information
- SHA-256 hash recording
- File size recording
- JSON metadata export
- Atomic metadata writing
"""

import json

from datetime import datetime, timezone
from pathlib import Path


class BackupMetadataError(Exception):
    """Raised when backup metadata generation fails."""


class BackupMetadataManager:
    """Generate and manage backup metadata."""

    def create_metadata(
        self,
        backup_result: dict,
        integrity_result: dict,
    ) -> dict:
        """
        Create metadata for verified backup files.

        Metadata is generated only when all files
        have passed SHA-256 integrity verification.
        """

        if not isinstance(backup_result, dict):
            raise BackupMetadataError(
                "Invalid backup result."
            )

        if not isinstance(integrity_result, dict):
            raise BackupMetadataError(
                "Invalid integrity result."
            )

        if integrity_result.get("status") != "VERIFIED":
            raise BackupMetadataError(
                "Cannot create metadata for unverified backups."
            )

        results = integrity_result.get("results", [])

        if not results:
            raise BackupMetadataError(
                "No integrity results available."
            )

        if integrity_result.get("failed_files") != 0:
            raise BackupMetadataError(
                "Backup contains files that failed verification."
            )

        if integrity_result.get("verified_files") != len(results):
            raise BackupMetadataError(
                "Not all backup files were verified."
            )

        backup_directory = Path(
            backup_result["backup_directory"]
        ).resolve()

        if not backup_directory.is_dir():
            raise BackupMetadataError(
                "Backup directory does not exist."
            )

        files_metadata = []

        for result in results:

            if result.get("status") != "VERIFIED":
                raise BackupMetadataError(
                    "An individual backup failed verification."
                )

            if result.get("hashes_match") is not True:
                raise BackupMetadataError(
                    "Original and backup hashes do not match."
                )

            original_path = Path(
                result["original_path"]
            ).resolve()

            backup_path = Path(
                result["backup_path"]
            ).resolve()

            if not original_path.is_file():
                raise BackupMetadataError(
                    f"Original file is missing: {original_path}"
                )

            if not backup_path.is_file():
                raise BackupMetadataError(
                    f"Backup file is missing: {backup_path}"
                )

            try:
                backup_path.relative_to(backup_directory)
            except ValueError as exc:
                raise BackupMetadataError(
                    "Backup file is outside the backup directory."
                ) from exc

            original_size = original_path.stat().st_size
            backup_size = backup_path.stat().st_size

            if original_size != backup_size:
                raise BackupMetadataError(
                    f"File size mismatch: {original_path.name}"
                )

            files_metadata.append(
                {
                    "original_filename": original_path.name,
                    "original_path": str(original_path),
                    "backup_filename": backup_path.name,
                    "backup_path": str(backup_path),
                    "original_size_bytes": original_size,
                    "backup_size_bytes": backup_size,
                    "sha256": result["original_hash"],
                    "integrity_status": "VERIFIED",
                }
            )

        metadata = {
            "metadata_version": "1.0",
            "backup_status": "VERIFIED",
            "created_at": datetime.now(
                timezone.utc
            ).isoformat(),
            "backup_directory": str(backup_directory),
            "total_files": len(files_metadata),
            "verified_files": len(files_metadata),
            "failed_files": 0,
            "files": files_metadata,
        }

        return metadata

    def export_metadata(
        self,
        metadata: dict,
        backup_directory: str | Path,
    ) -> Path:
        """
        Export backup metadata as JSON.

        Writes to a temporary file first and then
        atomically replaces the final metadata file.
        """

        if not isinstance(metadata, dict):
            raise BackupMetadataError(
                "Metadata must be a dictionary."
            )

        if metadata.get("backup_status") != "VERIFIED":
            raise BackupMetadataError(
                "Cannot export unverified backup metadata."
            )

        directory = Path(backup_directory).resolve()

        if not directory.is_dir():
            raise BackupMetadataError(
                "Backup directory does not exist."
            )

        metadata_path = directory / "backup_metadata.json"

        if metadata_path.exists():
            raise BackupMetadataError(
                f"Metadata file already exists: {metadata_path}"
            )

        temporary_path = directory / (
            "backup_metadata.tmp"
        )

        try:
            with temporary_path.open(
                "x",
                encoding="utf-8",
            ) as file:

                json.dump(
                    metadata,
                    file,
                    indent=4,
                    ensure_ascii=False,
                )

                file.write("\n")
                file.flush()

            temporary_path.replace(metadata_path)

            return metadata_path

        except Exception as exc:

            if temporary_path.exists():
                temporary_path.unlink()

            raise BackupMetadataError(
                f"Metadata export failed: {exc}"
            ) from exc
