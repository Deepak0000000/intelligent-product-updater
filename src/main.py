
"""
Main Application Entry Point

Module 15.3: Data Integrity, Backup and Recovery
Module 15.5: Security and Input Validation
Module 15.7: Application Monitoring and Execution History

Features:
- Centralized configuration and logging
- Secure input file validation
- Excel workbook structure and worksheet validation
- Automatic input backups
- SHA-256 integrity verification
- Backup metadata generation
- Safe dry-run workflow
- Execution summary export
- Unique execution IDs
- Execution duration tracking
- Success and failure monitoring
- Structured JSON execution history

Safety:
- Does not automatically approve proposals.
- Does not modify original Excel files.
- Does not process unverified backups.
- Does not apply catalogue updates during dry-run.
"""

from src.config import load_settings
from src.logging import setup_logging, get_logger

from src.backup import (
    BackupManager,
    FileIntegrityChecker,
    BackupIntegrityError,
    BackupMetadataManager,
)

from src.monitoring import ExecutionMonitor

from src.updates.real_excel_integration import RealExcelIntegration


logger = get_logger(__name__)


def get_next_summary_path(output_dir):
    """
    Return the next available execution summary filename.

    Existing reports are preserved and never overwritten.
    """
    output_dir = output_dir.resolve()

    version = 1

    while True:
        candidate = output_dir / f"execution_summary_v{version}.xlsx"

        if not candidate.exists():
            return candidate

        version += 1


def run_end_to_end_workflow():
    """Run workflow with backup, integrity and execution monitoring."""

    print("\n")
    print("=" * 65)
    print("INTELLIGENT PRODUCT CATALOGUE AND INVENTORY SYNCHRONIZATION")
    print("END-TO-END WORKFLOW")
    print("=" * 65)

    # Monitor is initialized after configuration and logging.
    monitor = None

    # Stores progress metrics for success or failure history.
    execution_metrics = {}

    try:
        # 1. Load configuration
        settings = load_settings()

        # 2. Initialize logging
        setup_logging(
            log_dir=settings.log_dir,
            log_level=settings.log_level,
        )

        logger.info("Application workflow started")
        logger.info("Environment: %s", settings.environment)
        logger.info("Debug mode: %s", settings.debug)

        # 3. Initialize execution monitoring
        monitor = ExecutionMonitor(
            history_dir=settings.log_dir / "execution_history"
        )

        expected_history_path = (
            monitor.history_dir
            / f"{monitor.execution_id}.json"
        )

        monitor.update_metrics(
            {
                "environment": settings.environment,
                "debug": settings.debug,
                "workflow_type": "DRY_RUN",
                "execution_history_path": str(expected_history_path),
            }
        )

        logger.info(
            "Execution monitoring initialized. Execution ID: %s",
            monitor.execution_id,
        )

        print("\nAPPLICATION CONFIGURATION")
        print("-" * 65)
        print(f"Environment: {settings.environment}")
        print(f"Debug mode: {settings.debug}")
        print(f"Log level: {settings.log_level}")

        # 4. Validate input files
        logger.info("Validating input Excel files")

        settings.validate_input_files()

        execution_metrics["input_validation"] = "PASSED"

        monitor.update_metrics(execution_metrics)

        logger.info("Input file validation successful")

        print("\nVALIDATING INPUT FILES")
        print("-" * 65)
        print(f"Catalogue: {settings.catalogue_path}")
        print(f"Farmer extract: {settings.farmer_path}")
        print("Input validation: PASSED")

        # 5. Validate Excel workbook structure
        logger.info("Validating Excel workbook structures")

        settings.validate_excel_workbooks()

        execution_metrics["workbook_validation"] = "PASSED"

        monitor.update_metrics(execution_metrics)

        logger.info("Excel workbook validation successful")

        print("\nVALIDATING EXCEL WORKBOOKS")
        print("-" * 65)
        print("Catalogue worksheet: Products")
        print("Farmer extract worksheet: Product Orders")
        print("Workbook structure validation: PASSED")

        # 6. Prepare runtime directories
        settings.ensure_runtime_directories()

        logger.info("Runtime directories prepared")

        # 7. Create automatic backups
        print("\nCREATING INPUT FILE BACKUPS")
        print("-" * 65)

        backup_manager = BackupManager(
            backup_dir=settings.backup_dir
        )

        backup_result = backup_manager.create_input_backups(
            catalogue_path=settings.catalogue_path,
            farmer_path=settings.farmer_path,
        )

        catalogue_backup = backup_result["catalogue_backup"]
        farmer_backup = backup_result["farmer_backup"]

        if not catalogue_backup.is_file():
            raise BackupIntegrityError(
                "Catalogue backup file was not created."
            )

        if not farmer_backup.is_file():
            raise BackupIntegrityError(
                "Farmer extract backup file was not created."
            )

        if backup_result["files_backed_up"] != 2:
            raise BackupIntegrityError(
                "Expected exactly two input backup files."
            )

        execution_metrics.update(
            {
                "backup_status": "SUCCESS",
                "files_backed_up": backup_result["files_backed_up"],
                "backup_directory": str(
                    backup_result["backup_directory"]
                ),
            }
        )

        monitor.update_metrics(execution_metrics)

        logger.info(
            "Input backups created: %s",
            backup_result["backup_directory"],
        )

        print("Backup status: SUCCESS")
        print(f"Backup directory: {backup_result['backup_directory']}")
        print(f"Files backed up: {backup_result['files_backed_up']}")

        # 8. Verify backup integrity
        print("\nVERIFYING BACKUP INTEGRITY")
        print("-" * 65)

        integrity_checker = FileIntegrityChecker()

        integrity_result = integrity_checker.verify_multiple_files(
            [
                (
                    settings.catalogue_path,
                    catalogue_backup,
                ),
                (
                    settings.farmer_path,
                    farmer_backup,
                ),
            ]
        )

        for file_result in integrity_result["results"]:
            logger.info(
                "Integrity check for %s: %s",
                file_result["original_path"].name,
                file_result["status"],
            )

        print(f"Integrity status: {integrity_result['status']}")
        print(f"Total files: {integrity_result['total_files']}")
        print(f"Verified files: {integrity_result['verified_files']}")
        print(f"Failed files: {integrity_result['failed_files']}")

        for file_result in integrity_result["results"]:
            print(
                f"{file_result['original_path'].name}: "
                f"{file_result['status']}"
            )

        if (
            integrity_result["status"] != "VERIFIED"
            or integrity_result["failed_files"] != 0
            or integrity_result["verified_files"] != 2
        ):
            raise BackupIntegrityError(
                "Input backup integrity verification failed."
            )

        execution_metrics.update(
            {
                "integrity_status": integrity_result["status"],
                "verified_files": integrity_result["verified_files"],
                "failed_files": integrity_result["failed_files"],
            }
        )

        monitor.update_metrics(execution_metrics)

        logger.info(
            "All input backups passed SHA-256 verification"
        )

        print("Backup integrity verification: PASSED")

        # 9. Generate backup metadata
        print("\nGENERATING BACKUP METADATA")
        print("-" * 65)

        metadata_manager = BackupMetadataManager()

        backup_metadata = metadata_manager.create_metadata(
            backup_result=backup_result,
            integrity_result=integrity_result,
        )

        metadata_path = metadata_manager.export_metadata(
            metadata=backup_metadata,
            backup_directory=backup_result["backup_directory"],
        )

        execution_metrics.update(
            {
                "backup_metadata_status": "SUCCESS",
                "backup_metadata_path": str(metadata_path),
            }
        )

        monitor.update_metrics(execution_metrics)

        logger.info(
            "Backup metadata generated: %s",
            metadata_path,
        )

        logger.info(
            "Backup metadata timestamp: %s",
            backup_metadata["created_at"],
        )

        print("Metadata status: SUCCESS")
        print(f"Metadata file: {metadata_path}")
        print(f"Created at (UTC): {backup_metadata['created_at']}")
        print(f"Total files recorded: {backup_metadata['total_files']}")
        print(f"Verified files: {backup_metadata['verified_files']}")

        # 10. Initialize integration
        integration = RealExcelIntegration(
            catalogue_path=settings.catalogue_path,
            farmer_path=settings.farmer_path,
        )

        summary_path = get_next_summary_path(
            settings.output_dir
        )

        execution_metrics["execution_summary_path"] = str(summary_path)

        monitor.update_metrics(execution_metrics)

        logger.info("Starting end-to-end dry-run workflow")
        logger.info("Execution summary path: %s", summary_path)

        print("\nSTARTING END-TO-END WORKFLOW")
        print("-" * 65)

        # 11. Execute workflow
        result = integration.run_with_execution_summary(
            output_path=str(summary_path)
        )

        # 12. Attach backup information
        result["backup_result"] = backup_result
        result["integrity_result"] = integrity_result
        result["backup_metadata"] = backup_metadata
        result["backup_metadata_path"] = metadata_path

        execution_summary = result.get(
            "execution_summary", {}
        )

        matching_summary = result.get(
            "matching_results", {}
        ).get("summary", {})

        proposal_summary = result.get(
            "proposal_summary", {}
        )

        # 13. Update final execution metrics
        execution_metrics.update(
            {
                "workflow_status": execution_summary.get(
                    "workflow_status", "UNKNOWN"
                ),
                "workflow_type": execution_summary.get(
                    "workflow_type", "UNKNOWN"
                ),
                "matching_summary": matching_summary,
                "proposal_summary": proposal_summary,
                "execution_summary_path": str(summary_path),
            }
        )

        monitor.update_metrics(execution_metrics)

        # 14. Finalize successful execution history
        history_path = monitor.complete()

        result["execution_id"] = monitor.execution_id
        result["execution_history_path"] = history_path

        logger.info(
            "Execution monitoring completed. Execution ID: %s",
            monitor.execution_id,
        )

        logger.info(
            "Execution history saved: %s",
            history_path,
        )

        # 15. Log workflow results
        logger.info(
            "Workflow status: %s",
            execution_summary.get("workflow_status", "UNKNOWN"),
        )

        logger.info(
            "Workflow type: %s",
            execution_summary.get("workflow_type", "UNKNOWN"),
        )

        logger.info(
            "Execution summary exported: %s",
            summary_path,
        )

        logger.info("Application workflow completed successfully")

        # 16. Display results
        print("\nEND-TO-END WORKFLOW RESULTS")
        print("-" * 65)

        print(
            "Workflow status:",
            execution_summary.get("workflow_status", "UNKNOWN"),
        )

        print(
            "Workflow type:",
            execution_summary.get("workflow_type", "UNKNOWN"),
        )

        print("\nMATCHING RESULTS")
        print("-" * 65)

        for metric, value in matching_summary.items():
            print(f"{metric}: {value}")

        print("\nPROPOSAL RESULTS")
        print("-" * 65)

        for metric, value in proposal_summary.items():
            print(f"{metric}: {value}")

        print("\nBACKUP RESULTS")
        print("-" * 65)
        print(f"Backup directory: {backup_result['backup_directory']}")
        print(f"Files backed up: {backup_result['files_backed_up']}")

        print("\nINTEGRITY RESULTS")
        print("-" * 65)
        print(f"Status: {integrity_result['status']}")
        print(f"Verified: {integrity_result['verified_files']}")
        print(f"Failed: {integrity_result['failed_files']}")

        print("\nBACKUP METADATA")
        print("-" * 65)
        print(f"Metadata file: {metadata_path}")
        print(f"Timestamp: {backup_metadata['created_at']}")
        print(f"Files recorded: {backup_metadata['total_files']}")

        print("\nEXECUTION SUMMARY EXPORT")
        print("-" * 65)
        print(result.get("execution_summary_export", {}))

        print("\nEXECUTION MONITORING")
        print("-" * 65)
        print(f"Execution ID: {monitor.execution_id}")
        print("Execution status: SUCCESS")
        print(f"Execution history: {history_path}")

        print("\nOUTPUT FILES")
        print("-" * 65)
        print(f"Execution summary: {summary_path}")
        print(f"Backup directory: {backup_result['backup_directory']}")
        print(f"Backup metadata: {metadata_path}")
        print(f"Execution history: {history_path}")

        print("\n" + "=" * 65)
        print("END-TO-END WORKFLOW FINISHED")
        print("=" * 65)

        return result

    except Exception as exc:

        # Record the failed execution without hiding the original error.
        if monitor is not None:
            try:
                history_path = monitor.fail(
                    exc,
                    metrics=execution_metrics,
                )

                logger.info(
                    "Failed execution history saved: %s",
                    history_path,
                )

                print("\nEXECUTION MONITORING")
                print("-" * 65)
                print(f"Execution ID: {monitor.execution_id}")
                print("Execution status: FAILED")
                print(f"Execution history: {history_path}")

            except Exception:
                logger.exception(
                    "Could not persist failed execution history"
                )

        logger.exception("End-to-end workflow failed")

        print("\nEND-TO-END WORKFLOW FAILED")
        print("Check logs/application.log for error details.")

        raise


def main():
    """Application entry point."""
    run_end_to_end_workflow()


if __name__ == "__main__":
    main()
