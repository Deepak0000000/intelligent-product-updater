
"""
Backup Recovery Manager

Module 15.3.5: Recovery from Backup

Features:
- Verified backup restoration
- Explicit recovery authorization
- Recovery copies of existing files
- SHA-256 verification after restoration
- Automatic rollback on failure
- Recovery result reporting
"""

import shutil

from datetime import datetime, timezone
from pathlib import Path

from src.backup.backup_verifier import (
    BackupVerifier,
    BackupVerificationError,
)

from src.backup.integrity_checker import (
    FileIntegrityChecker,
)


class RecoveryError(Exception):
    """Raised when a backup recovery operation fails."""


class RecoveryManager:
    """Safely restore files from verified backups."""

    def __init__(
        self,
        recovery_dir: str | Path = "recovery",
    ):
        self.recovery_dir = Path(
            recovery_dir
        ).resolve()

        self.verifier = BackupVerifier()
        self.integrity_checker = FileIntegrityChecker()

    def restore_backup(
        self,
        backup_directory: str | Path,
        destination_directory: str | Path,
        confirm: bool = False,
    ) -> dict:
        """
        Restore all files from a verified backup.

        Existing destination files are protected by creating
        recovery copies before replacement.

        Recovery must be explicitly authorized.
        """

        if confirm is not True:
            raise RecoveryError(
                "Recovery requires explicit authorization. "
                "Set confirm=True to proceed."
            )

        backup_dir = Path(
            backup_directory
        ).resolve()

        destination_dir = Path(
            destination_directory
        ).resolve()

        if not backup_dir.is_dir():
            raise RecoveryError(
                f"Backup directory does not exist: {backup_dir}"
            )

        if backup_dir == destination_dir:
            raise RecoveryError(
                "Backup and destination directories must differ."
            )

        try:
            destination_dir.relative_to(backup_dir)
        except ValueError:
            pass
        else:
            raise RecoveryError(
                "Destination cannot be inside the backup directory."
            )

        try:
            backup_dir.relative_to(destination_dir)
        except ValueError:
            pass
        else:
            raise RecoveryError(
                "Backup directory cannot be inside the destination."
            )

        # Verify all backup files before restoration.
        try:
            verification_result = self.verifier.verify_backup(
                backup_dir
            )
        except BackupVerificationError as exc:
            raise RecoveryError(
                f"Backup verification failed: {exc}"
            ) from exc

        if verification_result["status"] != "VERIFIED":
            raise RecoveryError(
                "Backup contains missing or corrupted files. "
                "Recovery cancelled."
            )

        metadata_path = (
            backup_dir / "backup_metadata.json"
        )

        import json

        try:
            metadata = json.loads(
                metadata_path.read_text(
                    encoding="utf-8"
                )
            )
        except (OSError, json.JSONDecodeError) as exc:
            raise RecoveryError(
                f"Unable to read backup metadata: {exc}"
            ) from exc

        file_records = metadata["files"]

        if not file_records:
            raise RecoveryError(
                "No files available for recovery."
            )

        # Validate every destination before changing anything.
        restore_items = []

        destination_names = set()

        for record in file_records:

            filename = record["original_filename"]

            if (
                not isinstance(filename, str)
                or not filename
                or Path(filename).name != filename
                or filename in {".", ".."}
            ):
                raise RecoveryError(
                    f"Unsafe original filename: {filename}"
                )

            if filename in destination_names:
                raise RecoveryError(
                    f"Duplicate recovery filename: {filename}"
                )

            destination_names.add(filename)

            backup_file = (
                backup_dir / record["backup_filename"]
            ).resolve()

            target_file = (
                destination_dir / filename
            ).resolve()

            try:
                backup_file.relative_to(backup_dir)
                target_file.relative_to(destination_dir)
            except ValueError as exc:
                raise RecoveryError(
                    "Recovery path escapes its designated directory."
                ) from exc

            if target_file.is_dir():
                raise RecoveryError(
                    f"Destination is a directory: {target_file}"
                )

            restore_items.append(
                {
                    "filename": filename,
                    "backup_path": backup_file,
                    "destination_path": target_file,
                    "expected_hash": record["sha256"],
                }
            )

        # Prepare a unique recovery transaction directory.
        timestamp = datetime.now(
            timezone.utc
        ).strftime("%Y%m%d_%H%M%S_%f")

        transaction_dir = (
            self.recovery_dir / f"recovery_{timestamp}"
        )

        existing_copies_dir = (
            transaction_dir / "existing_files"
        )

        restored_copies_dir = (
            transaction_dir / "restored_files"
        )

        try:
            self.recovery_dir.mkdir(
                parents=True,
                exist_ok=True,
            )

            transaction_dir.mkdir(
                exist_ok=False
            )

            existing_copies_dir.mkdir()
            restored_copies_dir.mkdir()

        except OSError as exc:
            raise RecoveryError(
                f"Unable to prepare recovery directory: {exc}"
            ) from exc

        # Record the existing state before restoration.
        existing_files = []
        restored_files = []

        try:
            for item in restore_items:

                target = item["destination_path"]

                if target.exists():

                    if not target.is_file():
                        raise RecoveryError(
                            f"Invalid destination file: {target}"
                        )

                    recovery_copy = (
                        existing_copies_dir / item["filename"]
                    )

                    shutil.copy2(
                        target,
                        recovery_copy,
                    )

                    existing_hash = (
                        self.integrity_checker.calculate_sha256(
                            target
                        )
                    )

                    copy_hash = (
                        self.integrity_checker.calculate_sha256(
                            recovery_copy
                        )
                    )

                    if existing_hash != copy_hash:
                        raise RecoveryError(
                            f"Recovery copy verification failed: "
                            f"{item['filename']}"
                        )

                    existing_files.append(
                        {
                            "destination": target,
                            "recovery_copy": recovery_copy,
                        }
                    )

            # Restore each backup file.
            for item in restore_items:

                target = item["destination_path"]

                target.parent.mkdir(
                    parents=True,
                    exist_ok=True,
                )

                temporary_target = (
                    restored_copies_dir / item["filename"]
                )

                shutil.copy2(
                    item["backup_path"],
                    temporary_target,
                )

                temporary_hash = (
                    self.integrity_checker.calculate_sha256(
                        temporary_target
                    )
                )

                if temporary_hash != item["expected_hash"]:
                    raise RecoveryError(
                        f"Restored copy hash mismatch: "
                        f"{item['filename']}"
                    )

                # Replace only after the temporary copy is verified.
                temporary_target.replace(target)

                restored_files.append(
                    {
                        "filename": item["filename"],
                        "destination": target,
                        "sha256": temporary_hash,
                    }
                )

                # Verify the final destination.
                final_hash = (
                    self.integrity_checker.calculate_sha256(
                        target
                    )
                )

                if final_hash != item["expected_hash"]:
                    raise RecoveryError(
                        f"Final restoration verification failed: "
                        f"{item['filename']}"
                    )

            return {
                "status": "SUCCESS",
                "backup_directory": backup_dir,
                "destination_directory": destination_dir,
                "recovery_directory": transaction_dir,
                "total_files": len(restore_items),
                "restored_files": len(restored_files),
                "existing_files_backed_up": len(existing_files),
                "results": restored_files,
            }

        except Exception as exc:

            rollback_errors = []

            # Restore original destination files.
            for item in reversed(existing_files):

                try:
                    shutil.copy2(
                        item["recovery_copy"],
                        item["destination"],
                    )

                    restored_hash = (
                        self.integrity_checker.calculate_sha256(
                            item["destination"]
                        )
                    )

                    expected_hash = (
                        self.integrity_checker.calculate_sha256(
                            item["recovery_copy"]
                        )
                    )

                    if restored_hash != expected_hash:
                        raise OSError(
                            "Rollback hash verification failed."
                        )

                except Exception as rollback_exc:
                    rollback_errors.append(
                        f"{item['destination']}: {rollback_exc}"
                    )

            # Remove files created by recovery that did not exist before.
            existing_paths = {
                item["destination"]
                for item in existing_files
            }

            for item in reversed(restored_files):

                if item["destination"] not in existing_paths:

                    try:
                        item["destination"].unlink(
                            missing_ok=True
                        )
                    except OSError as rollback_exc:
                        rollback_errors.append(
                            f"{item['destination']}: {rollback_exc}"
                        )

            if rollback_errors:
                raise RecoveryError(
                    f"Recovery failed: {exc}. "
                    f"Rollback also encountered errors: "
                    f"{rollback_errors}. "
                    f"Preserved recovery files: {transaction_dir}"
                ) from exc

            raise RecoveryError(
                f"Recovery failed. Original files were restored "
                f"where applicable. Reason: {exc}"
            ) from exc
