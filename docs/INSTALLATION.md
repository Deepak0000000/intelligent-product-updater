# Installation and Environment Setup Guide

This document explains how to install, configure, and run the Intelligent Product Catalogue and Inventory Synchronization System on a Windows machine.

## 1. System Requirements

| Requirement | Version |
|---|---|
| Operating System | Windows 10 or later |
| Python | 3.12 |
| Package Manager | uv |
| Git | Latest stable version |
| Code Editor | Visual Studio Code (recommended) |

## 2. Install Python

Download Python 3.12 from:

https://www.python.org/downloads/

During installation, enable **Add Python to PATH**.

Verify the installation:

```cmd
python --version
```

## 3. Install uv

Install uv using the official installation instructions:

https://docs.astral.sh/uv/getting-started/installation/

Verify:

```cmd
uv --version
```

## 4. Clone the Repository

Open Command Prompt and navigate to the directory where you want to store the project.

```cmd
git clone YOUR_REPOSITORY_URL
cd intelligent-product-updater
```

Replace `YOUR_REPOSITORY_URL` with the actual Git repository URL.

## 5. Create a Virtual Environment

Create a Python 3.12 virtual environment:

```cmd
uv venv --python 3.12
```

Activate it:

```cmd
.venv\Scripts\activate
```

Verify:

```cmd
python --version
```

The expected Python version is 3.12.x.

## 6. Install Dependencies

Install the packages listed in `requirements.txt`:

```cmd
uv pip install -r requirements.txt
```

Verify the installed packages:

```cmd
uv pip list
```

## 7. Configure Environment Variables

Create a `.env` file in the project root.

You can copy the example configuration:

```cmd
copy .env.example .env
```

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

The application uses the following configuration priority:

1. Environment variables.
2. `config/settings.yaml`.
3. Built-in defaults.

Do not commit your actual `.env` file to Git.

## 8. Prepare Input Files

Place the required Excel files inside the `input` directory:

```text
input/
├── product_catalogue.xlsx
└── farmer_extract.xlsx
```

Required worksheet names:

- Catalogue workbook: `Products`
- Farmer extract workbook: `Product Orders`

Ensure the input files follow the expected column mappings and workbook structure.

## 9. Run the Application

From the project root:

```cmd
uv run python -m src.main
```

The application performs input validation, backup creation, integrity verification, product matching, update proposal generation, and execution reporting.

## 10. Run the Review Dashboard

Start the Streamlit dashboard:

```cmd
uv run streamlit run ui/review_app.py
```

Use the dashboard to review, approve, or reject update proposals.

Only approved proposals can be exported.

## 11. Run Automated Tests

Run the complete test suite:

```cmd
uv run python -m pytest -q
```

Run tests with coverage:

```cmd
uv run python -m pytest --cov=src --cov-report=term-missing
```

## 12. Troubleshooting

### Python is not recognized

Check that Python 3.12 is installed and added to PATH.

### uv is not recognized

Install uv and restart Command Prompt or VS Code.

### Virtual environment activation fails

Run:

```cmd
.venv\Scripts\activate.bat
```

### Missing Python packages

Run:

```cmd
uv pip install -r requirements.txt
```

### Input file validation fails

Check:

- The Excel files exist.
- The file extensions are supported.
- The files are not empty or corrupted.
- Required worksheet names are correct.
- The configured paths are correct.

### Output file already exists

The application protects existing output files. Use a new output filename or allow the application to select the next available execution summary version.

## 13. Important Safety Notes

- Never replace the original input files with generated output files.
- Keep backups available.
- Do not commit `.env` or confidential Excel files.
- Review update proposals before approving them.
- Verify stock units before accepting inventory updates.

---

**Documentation:** Installation and Environment Setup  
**Project:** Intelligent Product Catalogue and Inventory Synchronization System  
**Python:** 3.12