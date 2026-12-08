# System Architecture and Workflow Documentation

## 1. Overview

The Intelligent Product Catalogue and Inventory Synchronization System follows a modular Python architecture.

Each module is responsible for a specific part of the synchronization process, making the application easier to maintain, test, and extend.

The architecture emphasizes:

- Accurate product matching.
- Data validation.
- Safe update proposals.
- Manual approval.
- Data integrity.
- Backup and recovery.
- Execution monitoring.
- Reliable reporting.

## 2. High-Level Architecture

```text
                 INPUT EXCEL FILES
                         |
             +-----------+-----------+
             |                       |
       Product Catalogue       Farmer Extract
             |                       |
             +-----------+-----------+
                         |
                 INPUT VALIDATION
                         |
                EXCEL WORKBOOK
                   VALIDATION
                         |
                BACKUP MANAGEMENT
                         |
               SHA-256 VERIFICATION
                         |
               BACKUP METADATA
                         |
                DATA INGESTION
                         |
               DATA NORMALIZATION
                         |
                BUSINESS VALIDATION
                         |
                PRODUCT MATCHING
                         |
             +-----------+-----------+
             |           |           |
          Exact       Fuzzy       Unmatched
         Matching    Matching      Records
             |           |           |
             +-----------+-----------+
                         |
                MATCHING REPORTS
                         |
                UPDATE PROPOSALS
                         |
                 MANUAL REVIEW
                         |
                 APPROVAL CHECK
                         |
                SAFE EXCEL EXPORT
                         |
             +-----------+-----------+
             |           |           |
          Catalogue    Audit     Execution
           Export      Report     Summary
                         |
                EXECUTION MONITORING
                         |
                 JSON HISTORY
```

## 3. Main Application Modules

### 3.1 Configuration Management

Location:

```text
src/config/
```

Responsibilities:

- Load application settings.
- Read YAML configuration.
- Process environment variables.
- Resolve application paths.
- Validate input files.
- Validate Excel workbook structure.
- Create required runtime directories.

### 3.2 Logging and Error Handling

Location:

```text
src/logging/
```

Responsibilities:

- Centralized application logging.
- Configurable logging levels.
- Console and file logging.
- Rotating log files.
- Consistent error reporting.

### 3.3 Data Ingestion

Location:

```text
src/ingestion/
```

Responsibilities:

- Read Excel workbooks.
- Validate input file signatures.
- Read required worksheets.
- Extract workbook metadata.
- Convert input records into DataFrames.

### 3.4 Data Normalization

Location:

```text
src/normalization/
```

Responsibilities:

- Standardize product names.
- Normalize text values.
- Handle inconsistent formatting.
- Apply configured synonyms.
- Prepare records for matching.

### 3.5 Business Validation

Location:

```text
src/validation/
```

Responsibilities:

- Validate product information.
- Check required fields.
- Identify invalid records.
- Detect business rule violations.
- Prevent unsafe updates.

### 3.6 Product Matching

Location:

```text
src/matching/
```

The matching system uses multiple matching stages.

**Exact Matching**

Identifies products using exact matching rules and configured identifiers.

**Fuzzy Matching**

Uses RapidFuzz to identify potential matches when exact matching is unsuccessful.

**Variant and Unit Validation**

Identifies product variant differences and incompatible measurement units.

The system avoids automatically accepting uncertain matches.

### 3.7 Update Proposal Management

Location:

```text
src/updates/
```

Responsibilities:

- Generate price update proposals.
- Generate MRP update proposals.
- Generate stock update proposals.
- Validate proposed changes.
- Track approval status.
- Apply approved changes through the export workflow.

### 3.8 Reporting

Location:

```text
src/reporting/
```

Responsibilities:

- Generate matching reports.
- Generate unmatched product reports.
- Export approved catalogue updates.
- Generate audit reports.
- Generate execution summaries.
- Protect existing output files.

### 3.9 Backup and Recovery

Location:

```text
src/backup/
```

Responsibilities:

- Create input backups.
- Calculate SHA-256 hashes.
- Verify backup integrity.
- Generate backup metadata.
- Verify backup metadata.
- Restore verified backups with explicit confirmation.
- Roll back failed recovery operations.

### 3.10 Application Monitoring

Location:

```text
src/monitoring/
```

Responsibilities:

- Generate unique execution IDs.
- Track workflow status.
- Record timestamps and execution duration.
- Store execution metrics.
- Record error information.
- Export execution history as JSON.

### 3.11 Review Dashboard

Location:

```text
ui/
```

Responsibilities:

- Display update proposals.
- Support manual review.
- Allow proposal approval or rejection.
- Support approved proposal export.

## 4. End-to-End Workflow

The application executes the following sequence:

1. Load application configuration.
2. Initialize centralized logging.
3. Start execution monitoring.
4. Validate input paths and files.
5. Validate Excel workbook structure.
6. Create input backups.
7. Verify backup integrity.
8. Generate backup metadata.
9. Read and normalize input data.
10. Validate business data.
11. Perform exact product matching.
12. Perform fuzzy matching for eligible unmatched records.
13. Identify variants, unit mismatches, and unmatched records.
14. Generate matching reports.
15. Generate update proposals.
16. Review proposals through the dashboard.
17. Approve or reject proposals.
18. Export approved changes to a separate Excel workbook.
19. Generate audit and execution reports.
20. Record execution history.

## 5. Data Safety Architecture

The system uses multiple layers of protection.

### Input Protection

- Validates file paths and file formats.
- Checks workbook structure.
- Restricts unsafe input paths.
- Rejects invalid input files.

### Backup Protection

- Creates backups before processing.
- Verifies backups using SHA-256.
- Stores backup metadata.
- Supports verified recovery.

### Update Protection

- Generates proposals instead of directly changing the original catalogue.
- Requires approval before export.
- Rejects unsafe or incompatible updates.
- Preserves original input files.

### Export Protection

- Uses temporary files.
- Validates generated workbooks.
- Publishes completed exports atomically.
- Prevents accidental overwrites.
- Cleans temporary files after failures.

## 6. Execution Monitoring

Every workflow execution receives a unique execution ID.

Execution history records include:

- Execution ID.
- Start timestamp.
- Completion timestamp.
- Execution duration.
- Workflow status.
- Execution metrics.
- Error information when applicable.

Execution history is stored in JSON format under:

```text
logs/execution_history/
```

## 7. Testing Architecture

The project uses Pytest for automated testing.

Testing covers:

- Unit testing.
- Integration testing.
- End-to-end workflow testing.
- Failure and recovery testing.
- Invalid-input testing.
- Security testing.
- Performance testing.
- Regression testing.

The latest reported test result is 340 passing tests.

## 8. Main Entry Point

The main application entry point is:

```text
src/main.py
```

Run the complete workflow using:

```cmd
uv run python -m src.main
```

The main entry point coordinates configuration, validation, backup, integrity verification, integration, reporting, and execution monitoring.

## 9. Architecture Benefits

The modular architecture provides:

- Separation of responsibilities.
- Easier debugging and maintenance.
- Independent module testing.
- Reusable components.
- Improved data safety.
- Better failure handling.
- Easier future expansion.

## 10. Future Architecture Enhancements

Potential improvements include:

- Database-backed catalogue management.
- REST API integration.
- Scheduled synchronization.
- Role-based approval permissions.
- Distributed processing for larger datasets.
- Cloud-based deployment.
- Automated notifications.

---

**Documentation:** System Architecture and Workflow  
**Project:** Intelligent Product Catalogue and Inventory Synchronization System