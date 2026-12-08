
"""
File Integrity Checker

Module 15.3.2: SHA-256 File Integrity Verification

Features:
- SHA-256 hash calculation
- Memory-efficient file reading
- Original and backup comparison
- Missing file detection
- Corrupted backup detection
"""


import hashlib

from pathlib import Path


class BackupIntegrityError(Exception):
    """Raised when file integrity verification fails."""


class FileIntegrityChecker:
    """Verify file integrity using SHA-256 hashes."""

    def __init__(self, chunk_size: int = 1024 * 1024):
        if not isinstance(chunk_size, int) or chunk_size <= 0:
            raise ValueError(
                "chunk_size must be a positive integer."
            )

        self.chunk_size = chunk_size

    def calculate_sha256(
        self,
        file_path: str | Path,
    ) -> str:
        """
        Calculate the SHA-256 hash of a file.

        Reads the file in chunks to avoid loading
        the entire file into memory.
        """

        path = Path(file_path)

        if not path.exists():
            raise BackupIntegrityError(
                f"File does not exist: {path}"
            )

        if not path.is_file():
            raise BackupIntegrityError(
                f"Path is not a file: {path}"
            )

        sha256_hash = hashlib.sha256()

        try:
            with path.open("rb") as file:

                while True:
                    chunk = file.read(self.chunk_size)

                    if not chunk:
                        break

                    sha256_hash.update(chunk)

            return sha256_hash.hexdigest()

        except OSError as exc:
            raise BackupIntegrityError(
                f"Unable to calculate file hash: {path}. "
                f"Reason: {exc}"
            ) from exc

    def verify_file(
        self,
        original_path: str | Path,
        backup_path: str | Path,
    ) -> dict:
        """
        Compare the SHA-256 hashes of an original
        file and its backup.
        """

        original = Path(original_path).resolve()
        backup = Path(backup_path).resolve()

        if original == backup:
            raise BackupIntegrityError(
                "Original and backup paths must be different."
            )

        original_hash = self.calculate_sha256(original)
        backup_hash = self.calculate_sha256(backup)

        hashes_match = original_hash == backup_hash

        return {
            "original_path": original,
            "backup_path": backup,
            "original_hash": original_hash,
            "backup_hash": backup_hash,
            "hashes_match": hashes_match,
            "status": (
                "VERIFIED"
                if hashes_match
                else "FAILED"
            ),
        }

    def verify_multiple_files(
        self,
        file_pairs: list[tuple[str | Path, str | Path]],
    ) -> dict:
        """
        Verify multiple original and backup file pairs.

        Returns results for every file pair.
        """

        if not file_pairs:
            raise BackupIntegrityError(
                "No file pairs supplied for verification."
            )

        results = []

        for original_path, backup_path in file_pairs:

            result = self.verify_file(
                original_path,
                backup_path,
            )

            results.append(result)

        all_verified = all(
            result["hashes_match"]
            for result in results
        )

        return {
            "status": (
                "VERIFIED"
                if all_verified
                else "FAILED"
            ),
            "total_files": len(results),
            "verified_files": sum(
                result["hashes_match"]
                for result in results
            ),
            "failed_files": sum(
                not result["hashes_match"]
                for result in results
            ),
            "results": results,
        }
