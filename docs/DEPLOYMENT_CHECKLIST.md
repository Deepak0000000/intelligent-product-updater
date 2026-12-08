# Production Deployment Checklist

## 1. Overview

This checklist describes the activities required before deploying the Intelligent Product Catalogue and Inventory Synchronization System into a production environment.

The objective is to ensure that the application is configured correctly, tested, secure, and ready for operational use.

## 2. Environment Preparation

- [ ] Install Python 3.12.
- [ ] Install uv.
- [ ] Clone the project repository.
- [ ] Create the virtual environment.
- [ ] Install all project dependencies.
- [ ] Verify the Python version.
- [ ] Verify that all required application directories exist.

## 3. Configuration

- [ ] Review `config/settings.yaml`.
- [ ] Review column mappings.
- [ ] Review matching rules.
- [ ] Review product synonyms.
- [ ] Review update rules.
- [ ] Configure environment variables.
- [ ] Set the application environment to production.
- [ ] Disable debug mode.
- [ ] Configure the appropriate logging level.
- [ ] Verify all configured paths.

## 4. Input Data Validation

- [ ] Confirm the catalogue workbook is available.
- [ ] Confirm the farmer extract workbook is available.
- [ ] Verify required worksheet names.
- [ ] Verify required columns.
- [ ] Confirm that input files are not corrupted.
- [ ] Check that file sizes are within configured limits.
- [ ] Confirm that input paths are permitted.
- [ ] Verify that the data is suitable for processing.

## 5. Backup and Recovery

- [ ] Verify backup directory permissions.
- [ ] Confirm that input backups are created successfully.
- [ ] Verify SHA-256 integrity checks.
- [ ] Confirm backup metadata generation.
- [ ] Verify backup metadata.
- [ ] Test recovery using a verified backup.
- [ ] Confirm recovery rollback behavior.
- [ ] Establish an appropriate backup retention policy.
- [ ] Maintain an independent backup copy.

## 6. Application Testing

- [ ] Run the complete automated test suite.
- [ ] Run integration tests.
- [ ] Run end-to-end workflow tests.
- [ ] Run failure and recovery tests.
- [ ] Run input validation tests.
- [ ] Run security tests.
- [ ] Run performance tests.
- [ ] Review test warnings and failures.
- [ ] Confirm that all tests pass.

Latest recorded test result during development: **340 passed**. Re-run the suite before each production release.

## 7. Matching and Update Validation

- [ ] Verify exact matching behavior.
- [ ] Verify fuzzy matching behavior.
- [ ] Review ambiguous product matches.
- [ ] Review unmatched products.
- [ ] Verify product variant handling.
- [ ] Verify unit mismatch detection.
- [ ] Verify price update proposals.
- [ ] Verify stock update proposals.
- [ ] Confirm manual approval requirements.
- [ ] Confirm that rejected proposals are excluded from exports.

## 8. Export and Data Safety

- [ ] Verify atomic Excel export.
- [ ] Verify temporary-file cleanup.
- [ ] Confirm existing output files cannot be overwritten accidentally.
- [ ] Verify generated workbook contents.
- [ ] Confirm original input workbooks remain unchanged.
- [ ] Verify audit report generation.
- [ ] Verify execution summary generation.

## 9. Logging and Monitoring

- [ ] Confirm application logs are generated.
- [ ] Verify log rotation.
- [ ] Confirm execution IDs are generated.
- [ ] Verify execution history JSON files.
- [ ] Verify successful execution status.
- [ ] Verify failed execution status.
- [ ] Confirm error information is recorded.
- [ ] Establish a process for monitoring failed executions.

## 10. Dashboard Verification

- [ ] Start the Streamlit dashboard.
- [ ] Verify proposal display.
- [ ] Verify proposal approval.
- [ ] Verify proposal rejection.
- [ ] Verify approved export.
- [ ] Confirm that the exported workbook is valid.
- [ ] Verify the dashboard's error handling.

## 11. Security Review

- [ ] Confirm `.env` is excluded from Git.
- [ ] Confirm confidential Excel files are excluded from Git.
- [ ] Review `.gitignore`.
- [ ] Verify input path restrictions.
- [ ] Verify file validation.
- [ ] Restrict access to backups and reports.
- [ ] Avoid storing credentials in source code.
- [ ] Review production configuration.

## 12. Deployment Verification

Run the application:

```cmd
uv run python -m src.main
```

Run the dashboard:

```cmd
uv run streamlit run ui/review_app.py
```

Run the complete test suite:

```cmd
uv run python -m pytest -q
```

Verify that the application completes successfully and generates the expected output files.

## 13. Post-Deployment Monitoring

After deployment:

- [ ] Monitor application logs.
- [ ] Monitor execution history.
- [ ] Check backup creation.
- [ ] Verify output files.
- [ ] Investigate failed executions.
- [ ] Review rejected and unmatched products.
- [ ] Monitor application performance.
- [ ] Periodically test recovery procedures.

## 14. Production Readiness Summary

The project includes the following production-readiness capabilities:

- Centralized configuration management.
- Centralized logging and error handling.
- Backup and recovery mechanisms.
- SHA-256 data integrity verification.
- Secure input validation.
- Atomic Excel exports.
- Performance optimization.
- Execution monitoring.
- Automated regression testing.
- Manual update approval.
- Reporting and audit functionality.

## 15. Final Deployment Approval

Before approving a production release, confirm:

- [ ] All required tests pass.
- [ ] Configuration has been reviewed.
- [ ] Input and output paths are correct.
- [ ] Backup and recovery procedures have been tested.
- [ ] Manual approval functionality works.
- [ ] Original input files remain protected.
- [ ] Logging and monitoring are operational.
- [ ] Documentation is available.
- [ ] Deployment approval has been obtained.

---

**Document:** Production Deployment Checklist  
**Project:** Intelligent Product Catalogue and Inventory Synchronization System  
**Python Version:** 3.12  
**Testing Framework:** Pytest