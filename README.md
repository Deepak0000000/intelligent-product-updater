# Intelligent Product Catalogue and Inventory Synchronization System

An intelligent Python-based application that automates product catalogue matching, price synchronization, inventory updates, and manual review between a product catalogue and farmer-provided Excel extracts.

The system combines exact matching, fuzzy matching, data validation, approval-based updates, automated backups, audit reporting, and execution monitoring to make catalogue synchronization safer and more reliable.

## Key Features

- **Excel Data Ingestion:** Reads product catalogue and farmer extract workbooks.
- **Data Validation:** Validates input files, workbook structure, required columns, and data quality.
- **Intelligent Product Matching:** Uses exact matching and RapidFuzz-based fuzzy matching to identify corresponding products.
- **Variant and Unit Validation:** Detects potential variant and unit mismatches instead of forcing uncertain matches.
- **Price Synchronization:** Prepares sale price and MRP update proposals.
- **Inventory Synchronization:** Calculates stock update proposals while respecting quantity and unit compatibility.
- **Manual Review Dashboard:** Allows users to review, approve, or reject proposed updates.
- **Safe Excel Export:** Uses temporary files and atomic publishing to protect existing output files.
- **Backup and Recovery:** Creates input backups, verifies file integrity using SHA-256, and supports controlled recovery.
- **Audit Reporting:** Generates audit reports and consolidated execution summaries.
- **Execution Monitoring:** Records execution IDs, timestamps, duration, status, metrics, and failure details.
- **Automated Testing:** Includes unit, integration, regression, security, recovery, and performance tests.

## Technology Stack

| Technology | Purpose |
|---|---|
| Python 3.12 | Core application |
| Pandas | Data processing |
| OpenPyXL | Excel workbook operations |
| RapidFuzz | Fuzzy product matching |
| NumPy | Numerical operations |
| Pydantic | Data validation |
| Pandera | DataFrame validation |
| Streamlit | Review dashboard |
| PyYAML | YAML configuration |
| Python-dotenv | Environment variable management |
| Pytest | Automated testing |
| Hypothesis | Property-based testing |
| Ruff | Code quality checks |
| uv | Dependency and environment management |

## Project Structure

```text
intelligent-product-updater/
│
├── config/
│   ├── column_mapping.yaml
│   ├── matching_rules.yaml
│   ├── settings.yaml
│   ├── synonyms.yaml
│   └── update_rules.yaml
│
├── docs/
│   ├── ARCHITECTURE.md
│   ├── CONFIGURATION.md
│   ├── DASHBOARD_USER_GUIDE.md
│   ├── DEPLOYMENT_CHECKLIST.md
│   ├── INSTALLATION.md
│   └── SECURITY_AND_BACKUP.md
│
├── input/
│   └── Excel input files
│
├── output/
│   └── Generated reports and exports
│
├── src/
│   ├── backup/
│   ├── config/
│   ├── ingestion/
│   ├── inventory/
│   ├── logging/
│   ├── matching/
│   ├── monitoring/
│   ├── preprocessing/
│   ├── reporting/
│   ├── updates/
│   ├── validation/
│   └── main.py
│
├── tests/
│   ├── monitoring/
│   ├── performance/
│   └── ...
│
├── ui/
│   └── review_app.py
│
├── .env.example
├── .gitignore
├── .python-version
├── pyproject.toml
├── requirements.txt
├── uv.lock
└── README.md
```

## Application Workflow

```text
Input Excel Workbooks
        |
        v
Input File and Workbook Validation
        |
        v
Backup and Integrity Verification
        |
        v
Data Ingestion and Preprocessing
        |
        v
Exact Product Matching
        |
        v
Fuzzy Product Matching
        |
        v
Unit, Variant and Data Validation
        |
        v
Update Proposal Generation
        |
        v
Manual Review and Approval
        |
        v
Safe Excel Export
        |
        v
Audit Report and Execution Summary
        |
        v
Execution History and Monitoring
```

## Installation and Setup

### Prerequisites

- Python 3.12 or 3.13
- uv package manager
- Git

### 1. Clone the repository

```bash
git clone YOUR_GITHUB_REPOSITORY_URL
cd intelligent-product-updater
```

Replace the placeholder with the actual repository URL.

### 2. Install dependencies

```bash
uv sync --extra dev
```

This installs the application dependencies and development tools.

### 3. Configure environment variables

Copy `.env.example` to `.env` and adjust the values if required.

Example configuration:

```dotenv
APP_ENV=development
APP_DEBUG=false
LOG_LEVEL=INFO
CATALOGUE_PATH=input/product_catalogue.xlsx
FARMER_PATH=input/farmer_extract.xlsx
OUTPUT_DIR=output
LOG_DIR=logs
BACKUP_DIR=backups
```

Keep `.env` private. Never commit credentials or sensitive configuration.

### 4. Prepare input files

Place the required Excel workbooks in the `input/` directory:

- `product_catalogue.xlsx`
- `farmer_extract.xlsx`

The catalogue workbook must contain the expected `Products` worksheet, and the farmer extract must contain the expected `Product Orders` worksheet.

## Running the Application

### Run the main synchronization workflow

```bash
uv run python -m src.main
```

The workflow validates inputs, creates backups, performs matching and validation, prepares update proposals, and generates execution reports.

### Launch the review dashboard

```bash
uv run streamlit run ui/review_app.py
```

Use the dashboard to inspect proposed updates and approve or reject them according to the review workflow.

## Product Matching Strategy

The application uses a precision-first matching approach.

1. Exact matching identifies direct product matches.
2. Fuzzy matching evaluates eligible unmatched products.
3. Variant checks prevent parent products and child variants from being treated as interchangeable.
4. Unit validation identifies incompatible quantity units.
5. Ambiguous or uncertain matches are kept for manual review.

The application avoids forcing weak matches because incorrect product synchronization can lead to inventory and pricing errors.

## Inventory and Price Update Safety

- Price proposals are generated only when values actually need updating.
- Stock updates require compatible quantity and unit semantics.
- Existing catalogue columns and unrelated data are preserved.
- Original input workbooks are not overwritten.
- Duplicate item codes are treated cautiously.
- Update proposals require approval before actual catalogue changes.
- Existing output files are protected from accidental overwriting.

## Backup, Recovery and Security

The application includes:

- Input file validation and project-path restrictions.
- Excel workbook integrity checks.
- Timestamped backups.
- SHA-256 backup integrity verification.
- Backup metadata generation.
- Controlled recovery with explicit confirmation.
- Rollback protection during recovery.
- Atomic output publishing.
- Centralized logging and execution history.

See `docs/SECURITY_AND_BACKUP.md` for additional details.

## Running Tests

Run the complete test suite:

```bash
uv run python -m pytest -q
```

Run tests with verbose output:

```bash
uv run python -m pytest -v
```

Run tests with coverage:

```bash
uv run python -m pytest --cov=src --cov-report=term-missing
```

The project has successfully completed **340 automated tests** in the development environment.

## Documentation

Additional project documentation is available in the `docs/` directory:

| Document | Description |
|---|---|
| `ARCHITECTURE.md` | System architecture and workflow |
| `CONFIGURATION.md` | Configuration and environment settings |
| `DASHBOARD_USER_GUIDE.md` | Review dashboard instructions |
| `SECURITY_AND_BACKUP.md` | Security, backup and recovery |
| `DEPLOYMENT_CHECKLIST.md` | Deployment readiness checklist |
| `INSTALLATION.md` | Installation instructions |

## Current Project Status

The project includes implemented matching, synchronization, review, reporting, backup, recovery, monitoring, security, and performance components.

The full automated test suite has passed with 340 tests in the development environment.

The project has undergone production-readiness hardening and testing. It has not been represented as a live production deployment.

## Future Enhancements

- Advanced multilingual product matching.
- Improved matching analytics and confidence scoring.
- Enhanced dashboard visualizations.
- Scheduled synchronization.
- Cloud deployment and integration.
- Additional monitoring and operational metrics.

## Author

Developed as a Python-based intelligent product catalogue and inventory synchronization project.

