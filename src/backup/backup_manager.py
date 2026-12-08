
"""
Automatic Input File Backup Manager

Module 15.3.1: Automatic Input File Backups

Features:
- Timestamped backup directories
- Catalogue and farmer extract backups
- Original file preservation
- Duplicate backup protection
- Incomplete backup cleanup
"""

import shutil

from datetime import datetime
from pathlib import Path


class BackupError(Exception):
    """Raised when a backup operation fails."""


class BackupManager:
    """Manage automatic backups of application input files."""

    def __init__(self, backup_dir: str | Path = "backups"):
        self.backup_dir = Path(backup_dir).resolve()

    def _validate_source(self, source_path: str | Path) -> Path:
        """Validate an input file before backing it up."""

        source = Path(source_path).resolve()

        if not source.exists():
            raise BackupError(
                f"Source file does not exist: {source}"
            )

        if not source.is_file():
            raise BackupError(
                f"Source path is not a file: {source}"
            )

        # Prevent backing up files already inside the backup directory.
        try:
            source.relative_to(self.backup_dir)
        except ValueError:
            pass
        else:
            raise BackupError(
                "Source file cannot be inside the backup directory."
            )

        return source

    def create_input_backups(
        self,
        catalogue_path: str | Path,
        farmer_path: str | Path,
    ) -> dict:
        """
        Create timestamped backups of both input files.

        Returns:
            Dictionary containing backup directory and file paths.
        """

        catalogue = self._validate_source(catalogue_path)
        farmer = self._validate_source(farmer_path)

        if catalogue == farmer:
            raise BackupError(
                "Catalogue and farmer input paths must be different."
            )

        timestamp = datetime.now().strftime(
            "%Y%m%d_%H%M%S_%f"
        )

        backup_path = (
            self.backup_dir / f"backup_{timestamp}"
        )

        if backup_path.exists():
            raise BackupError(
                f"Backup directory already exists: {backup_path}"
            )

        created_files = []

        try:
            backup_path.mkdir(
                parents=True,
                exist_ok=False,
            )

            catalogue_backup = (
                backup_path / catalogue.name
            )

            farmer_backup = (
                backup_path / farmer.name
            )

            # Preserve file contents and metadata.
            shutil.copy2(
                catalogue,
                catalogue_backup,
            )
            created_files.append(catalogue_backup)

            shutil.copy2(
                farmer,
                farmer_backup,
            )
            created_files.append(farmer_backup)

            return {
                "status": "SUCCESS",
                "backup_directory": backup_path,
                "catalogue_backup": catalogue_backup,
                "farmer_backup": farmer_backup,
                "files_backed_up": len(created_files),
            }

        except Exception as exc:

            # Remove only the incomplete directory created by this run.
            if backup_path.exists():
                shutil.rmtree(
                    backup_path,
                    ignore_errors=True,
                )

            raise BackupError(
                f"Input backup creation failed: {exc}"
            ) from exc
