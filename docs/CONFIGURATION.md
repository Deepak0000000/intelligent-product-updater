# Configuration Management Guide

## 1. Overview

The Intelligent Product Catalogue and Inventory Synchronization System uses centralized configuration management.

Configuration values are loaded from three sources:

1. Environment variables (`.env` and system environment).
2. YAML configuration files in the `config/` directory.
3. Built-in application defaults.

**Priority:** Environment variables override YAML settings, and YAML settings override built-in defaults.

## 2. Configuration Directory

```text
config/
├── settings.yaml
├── column_mapping.yaml
├── matching_rules.yaml
├── synonyms.yaml
└── update_rules.yaml
```

### Configuration files

| File | Purpose |
|---|---|
| `settings.yaml` | Application environment, logging and directory paths |
| `column_mapping.yaml` | Input column mapping configuration |
| `matching_rules.yaml` | Product matching configuration |
| `synonyms.yaml` | Alternative product names and terminology |
| `update_rules.yaml` | Product update and synchronization rules |

## 3. Application Settings

The main settings file is `config/settings.yaml`.

Example:

```yaml
environment: development
debug: false
log_level: INFO

paths:
  catalogue: input/product_catalogue.xlsx
  farmer: input/farmer_extract.xlsx
  output: output
  logs: logs
  backups: backups
```

### Setting descriptions

| Setting | Description |
|---|---|
| `environment` | Application execution environment |
| `debug` | Enables or disables debug mode |
| `log_level` | Controls logging verbosity |
| `paths.catalogue` | Catalogue Excel file location |
| `paths.farmer` | Farmer extract Excel file location |
| `paths.output` | Generated report directory |
| `paths.logs` | Application log directory |
| `paths.backups` | Backup storage directory |

## 4. Environment Variables

The project uses a `.env` file for environment-specific configuration.

Example:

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

### Environment variable reference

| Variable | Purpose |
|---|---|
| `APP_ENV` | Application environment |
| `APP_DEBUG` | Debug mode |
| `LOG_LEVEL` | Logging level |
| `CATALOGUE_PATH` | Catalogue file path |
| `FARMER_PATH` | Farmer extract file path |
| `OUTPUT_DIR` | Output directory |
| `LOG_DIR` | Log directory |
| `BACKUP_DIR` | Backup directory |

## 5. Supported Environments

The application supports environment-based configuration.

Typical environment values include:

- `development`
- `testing`
- `production`

Use `development` during local development and `testing` for automated tests. Production deployment should use an explicitly configured production environment.

## 6. Logging Configuration

The application supports the following logging levels:

- `DEBUG`
- `INFO`
- `WARNING`
- `ERROR`
- `CRITICAL`

Example:

```dotenv
LOG_LEVEL=INFO
```

Application logs are stored in the configured log directory.

## 7. Path Configuration and Validation

All relative paths are resolved from the project root.

The application validates input files before processing.

Security checks include:

- Input file existence.
- Regular-file validation.
- Supported Excel extension validation.
- File size restrictions.
- Project-directory path restrictions.
- Excel workbook structure validation.
- Required worksheet validation.

The application rejects invalid or unsafe input paths before starting the workflow.

## 8. Security Recommendations

- Never commit `.env` to a public repository.
- Keep `.env.example` as a template without confidential values.
- Do not store passwords, API keys, or sensitive credentials in source code.
- Restrict access to input files, backups, and generated reports.
- Review configuration changes before production deployment.
- Keep production and development configurations separate.

## 9. Configuration Module

Centralized configuration is implemented in:

```text
src/config/settings.py
```

The module provides:

- `Settings`
- `ConfigurationError`
- `load_settings()`
- Input file validation.
- Excel workbook validation.
- Runtime directory management.

## 10. Summary

Centralized configuration makes the application easier to maintain, test, and deploy across different environments.

It also provides a consistent mechanism for managing file paths, logging, application behavior, and input validation.

---

**Documentation:** Configuration Management  
**Project:** Intelligent Product Catalogue and Inventory Synchronization System