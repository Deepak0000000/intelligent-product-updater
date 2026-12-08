
"""
Centralized Application Configuration

Module 15.1: Configuration and Environment Management
Module 15.5.1: Secure Input File Validation
Module 15.5.2: Excel Workbook Validation

Configuration priority:
1. Environment variables
2. config/settings.yaml
3. Built-in defaults

Security:
- Validates input file existence.
- Restricts input paths to the project directory.
- Rejects directories and non-regular files.
- Allows only supported Excel extensions.
- Enforces maximum input file size.
- Validates Excel ZIP archive integrity.
- Verifies workbook readability.
- Checks required worksheet names.
- Opens workbooks in read-only mode.
- Never modifies original input workbooks.
"""

import os
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from xml.etree.ElementTree import ParseError

import yaml
from dotenv import load_dotenv
from openpyxl import load_workbook


class ConfigurationError(Exception):
    """Raised when application configuration is invalid."""


# -------------------------------------------------
# Input Workbook Security Configuration
# -------------------------------------------------

ALLOWED_INPUT_EXTENSIONS = {".xlsx"}

MAX_INPUT_FILE_SIZE_MB = 50

MAX_INPUT_FILE_SIZE_BYTES = (
    MAX_INPUT_FILE_SIZE_MB * 1024 * 1024
)

# Required worksheet names for the application.
REQUIRED_WORKSHEETS = {
    "Catalogue": "Products",
    "Farmer extract": "Product Orders",
}


# -------------------------------------------------
# Application Settings
# -------------------------------------------------

@dataclass(frozen=True)
class Settings:
    """Validated application settings."""

    project_root: Path
    environment: str
    debug: bool
    log_level: str

    catalogue_path: Path
    farmer_path: Path

    output_dir: Path
    log_dir: Path
    backup_dir: Path

    # -------------------------------------------------
    # Runtime Directories
    # -------------------------------------------------

    def ensure_runtime_directories(self) -> None:
        """Create directories used for generated application files."""

        for directory in (
            self.output_dir,
            self.log_dir,
            self.backup_dir,
        ):
            directory.mkdir(
                parents=True,
                exist_ok=True,
            )

    # -------------------------------------------------
    # Secure Input File Validation
    # -------------------------------------------------

    def validate_input_files(self) -> None:
        """
        Validate input file paths and basic file properties.

        Security checks:
        1. Input files must exist.
        2. Input paths must resolve inside the project directory.
        3. Input paths must point to regular files.
        4. Only supported Excel extensions are accepted.
        5. File size must not exceed the configured limit.
        """

        input_files = {
            "Catalogue": self.catalogue_path,
            "Farmer extract": self.farmer_path,
        }

        errors = []

        # Validate project root.
        try:
            project_root = self.project_root.resolve(
                strict=True
            )

            if not project_root.is_dir():
                raise ConfigurationError(
                    "Project root is not a directory."
                )

        except (OSError, RuntimeError) as exc:
            raise ConfigurationError(
                f"Could not resolve project root: {exc}"
            ) from exc

        # Validate each input file.
        for label, file_path in input_files.items():

            # Resolve path and detect missing files.
            try:
                resolved_path = file_path.resolve(
                    strict=True
                )

            except FileNotFoundError:
                errors.append(
                    f"{label}: Input file does not exist: "
                    f"{file_path}"
                )
                continue

            except (OSError, RuntimeError) as exc:
                errors.append(
                    f"{label}: Could not resolve input path: {exc}"
                )
                continue

            # Prevent paths outside the project directory.
            try:
                resolved_path.relative_to(project_root)

            except ValueError:
                errors.append(
                    f"{label}: Input path is outside the "
                    f"project directory: {resolved_path}"
                )
                continue

            # Reject directories and non-regular files.
            try:
                if not resolved_path.is_file():
                    errors.append(
                        f"{label}: Input path is not a regular file: "
                        f"{resolved_path}"
                    )
                    continue

            except OSError as exc:
                errors.append(
                    f"{label}: Could not inspect input file: {exc}"
                )
                continue

            # Validate Excel extension.
            extension = resolved_path.suffix.lower()

            if extension not in ALLOWED_INPUT_EXTENSIONS:
                errors.append(
                    f"{label}: Unsupported file extension "
                    f"'{extension}'. Allowed extensions: "
                    f"{sorted(ALLOWED_INPUT_EXTENSIONS)}"
                )
                continue

            # Validate file size.
            try:
                file_size = resolved_path.stat().st_size

            except OSError as exc:
                errors.append(
                    f"{label}: Could not inspect file size: {exc}"
                )
                continue

            if file_size <= 0:
                errors.append(
                    f"{label}: Input file is empty: {resolved_path}"
                )
                continue

            if file_size > MAX_INPUT_FILE_SIZE_BYTES:

                actual_size_mb = (
                    file_size / (1024 * 1024)
                )

                errors.append(
                    f"{label}: File exceeds the maximum allowed "
                    f"size of {MAX_INPUT_FILE_SIZE_MB} MB. "
                    f"Actual size: {actual_size_mb:.2f} MB."
                )

        # Preserve the original error-message contract.
        if errors:

            error_details = "\n".join(
                f"- {error}" for error in errors
            )

            raise ConfigurationError(
                "Required input file validation failed:\n"
                f"{error_details}"
            )

    # -------------------------------------------------
    # Excel Workbook Validation
    # -------------------------------------------------

    def validate_excel_workbooks(self) -> None:
        """
        Validate the actual structure of input Excel workbooks.

        Checks:
        1. File must be a valid ZIP-based XLSX archive.
        2. ZIP archive must pass its CRC integrity check.
        3. Workbook must be readable by openpyxl.
        4. Required worksheet must exist.
        5. Original workbook is opened in read-only mode.

        This method does not modify or save input workbooks.

        Run validate_input_files() before this method.
        """

        input_files = {
            "Catalogue": self.catalogue_path,
            "Farmer extract": self.farmer_path,
        }

        errors = []

        for label, file_path in input_files.items():

            resolved_path = file_path

            workbook = None

            try:
                # -----------------------------------------
                # Check whether the file is a valid ZIP.
                # XLSX files use the ZIP archive format.
                # -----------------------------------------

                if not zipfile.is_zipfile(resolved_path):
                    errors.append(
                        f"{label}: File is not a valid XLSX "
                        f"workbook archive: {resolved_path}"
                    )
                    continue

                # -----------------------------------------
                # Verify ZIP archive integrity.
                # -----------------------------------------

                with zipfile.ZipFile(
                    resolved_path,
                    mode="r",
                ) as archive:

                    corrupted_member = archive.testzip()

                    if corrupted_member is not None:
                        errors.append(
                            f"{label}: Workbook archive "
                            f"integrity check failed. "
                            f"Corrupted member: {corrupted_member}"
                        )
                        continue

                    required_parts = {
                        "[Content_Types].xml",
                        "xl/workbook.xml",
                    }

                    missing_parts = (
                        required_parts - set(archive.namelist())
                    )

                    if missing_parts:
                        errors.append(
                            f"{label}: Workbook is missing "
                            f"required Excel components: "
                            f"{sorted(missing_parts)}"
                        )
                        continue

                # -----------------------------------------
                # Open workbook in read-only mode.
                # -----------------------------------------

                workbook = load_workbook(
                    filename=resolved_path,
                    read_only=True,
                    data_only=False,
                )

                # -----------------------------------------
                # Validate required worksheet.
                # -----------------------------------------

                required_sheet = REQUIRED_WORKSHEETS[label]

                if required_sheet not in workbook.sheetnames:

                    errors.append(
                        f"{label}: Required worksheet "
                        f"'{required_sheet}' was not found. "
                        f"Available worksheets: "
                        f"{workbook.sheetnames}"
                    )

                    continue

            except (
                zipfile.BadZipFile,
                OSError,
                ValueError,
                KeyError,
                ParseError,
            ) as exc:

                errors.append(
                    f"{label}: Invalid or corrupted Excel "
                    f"workbook: {exc}"
                )

            except Exception as exc:

                errors.append(
                    f"{label}: Could not validate Excel workbook: "
                    f"{type(exc).__name__}: {exc}"
                )

            finally:

                if workbook is not None:
                    try:
                        workbook.close()

                    except Exception:
                        pass

        # -----------------------------------------
        # Report all workbook validation errors.
        # -----------------------------------------

        if errors:

            error_details = "\n".join(
                f"- {error}" for error in errors
            )

            raise ConfigurationError(
                "Excel workbook validation failed:\n"
                f"{error_details}"
            )


# -------------------------------------------------
# Path Resolution
# -------------------------------------------------

def _resolve_path(
    project_root: Path,
    value: Any,
    setting_name: str,
) -> Path:
    """Resolve a configured path relative to the project root."""

    if not isinstance(value, (str, Path)):
        raise ConfigurationError(
            f"Invalid path setting '{setting_name}'. "
            "Expected a non-empty string."
        )

    value = str(value).strip()

    if not value:
        raise ConfigurationError(
            f"Path setting '{setting_name}' cannot be empty."
        )

    try:
        path = Path(value).expanduser()

        if not path.is_absolute():
            path = project_root / path

        return path.resolve()

    except (OSError, RuntimeError, ValueError) as exc:
        raise ConfigurationError(
            f"Could not resolve path setting '{setting_name}': {exc}"
        ) from exc


# -------------------------------------------------
# Boolean Parsing
# -------------------------------------------------

def _parse_bool(
    value: Any,
    setting_name: str,
) -> bool:
    """Convert supported boolean values into bool."""

    if isinstance(value, bool):
        return value

    if isinstance(value, str):

        normalized = value.strip().lower()

        if normalized in {"true", "1", "yes", "on"}:
            return True

        if normalized in {"false", "0", "no", "off"}:
            return False

    raise ConfigurationError(
        f"Invalid boolean value for '{setting_name}': {value!r}"
    )


# -------------------------------------------------
# YAML Configuration Loading
# -------------------------------------------------

def _load_yaml_config(config_path: Path) -> dict:
    """Load YAML configuration safely."""

    if not config_path.exists():
        return {}

    try:
        with config_path.open(
            "r",
            encoding="utf-8",
        ) as file:

            data = yaml.safe_load(file)

    except yaml.YAMLError as exc:
        raise ConfigurationError(
            f"Invalid YAML configuration file: {config_path}"
        ) from exc

    except OSError as exc:
        raise ConfigurationError(
            f"Could not read YAML configuration file: {exc}"
        ) from exc

    if data is None:
        return {}

    if not isinstance(data, dict):
        raise ConfigurationError(
            "The settings.yaml root must contain a YAML mapping."
        )

    return data


# -------------------------------------------------
# Main Settings Loader
# -------------------------------------------------

def load_settings(
    project_root: Path | str | None = None,
) -> Settings:
    """
    Load and validate application settings.

    Environment variables override YAML settings.
    YAML settings override built-in defaults.
    """

    if project_root is None:

        root = Path(__file__).resolve().parents[2]

    else:

        try:
            root = (
                Path(project_root)
                .expanduser()
                .resolve()
            )

        except (OSError, RuntimeError, ValueError) as exc:
            raise ConfigurationError(
                f"Invalid project root: {exc}"
            ) from exc

    env_file = root / ".env"

    config_file = root / "config" / "settings.yaml"

    # Load .env without overriding system variables.
    try:
        load_dotenv(
            dotenv_path=env_file,
            override=False,
        )

    except (OSError, ValueError) as exc:
        raise ConfigurationError(
            f"Could not load environment configuration: {exc}"
        ) from exc

    config = _load_yaml_config(config_file)

    paths_config = config.get("paths", {})

    if not isinstance(paths_config, dict):
        raise ConfigurationError(
            "'paths' in settings.yaml must be a mapping."
        )

    # -------------------------------------------------
    # Application Environment
    # -------------------------------------------------

    environment = os.getenv(
        "APP_ENV",
        config.get("environment", "development"),
    )

    if (
        not isinstance(environment, str)
        or not environment.strip()
    ):
        raise ConfigurationError(
            "APP_ENV/environment must be a non-empty string."
        )

    environment = environment.strip().lower()

    allowed_environments = {
        "development",
        "testing",
        "production",
    }

    if environment not in allowed_environments:
        raise ConfigurationError(
            f"Invalid environment '{environment}'. "
            f"Allowed values: {sorted(allowed_environments)}"
        )

    # -------------------------------------------------
    # Debug Configuration
    # -------------------------------------------------

    debug_value = os.getenv(
        "APP_DEBUG",
        config.get("debug", False),
    )

    debug = _parse_bool(
        debug_value,
        "APP_DEBUG",
    )

    # -------------------------------------------------
    # Logging Configuration
    # -------------------------------------------------

    log_level = os.getenv(
        "LOG_LEVEL",
        config.get("log_level", "INFO"),
    )

    if not isinstance(log_level, str):
        raise ConfigurationError(
            "LOG_LEVEL must be a string."
        )

    log_level = log_level.strip().upper()

    allowed_log_levels = {
        "DEBUG",
        "INFO",
        "WARNING",
        "ERROR",
        "CRITICAL",
    }

    if log_level not in allowed_log_levels:
        raise ConfigurationError(
            f"Invalid log level '{log_level}'. "
            f"Allowed values: {sorted(allowed_log_levels)}"
        )

    # -------------------------------------------------
    # Input and Output Path Configuration
    # -------------------------------------------------

    catalogue_value = os.getenv(
        "CATALOGUE_PATH",
        paths_config.get(
            "catalogue",
            "input/product_catalogue.xlsx",
        ),
    )

    farmer_value = os.getenv(
        "FARMER_PATH",
        paths_config.get(
            "farmer",
            "input/farmer_extract.xlsx",
        ),
    )

    output_value = os.getenv(
        "OUTPUT_DIR",
        paths_config.get(
            "output",
            "output",
        ),
    )

    log_value = os.getenv(
        "LOG_DIR",
        paths_config.get(
            "logs",
            "logs",
        ),
    )

    backup_value = os.getenv(
        "BACKUP_DIR",
        paths_config.get(
            "backups",
            "backups",
        ),
    )

    # -------------------------------------------------
    # Build Settings Object
    # -------------------------------------------------

    return Settings(
        project_root=root,
        environment=environment,
        debug=debug,
        log_level=log_level,

        catalogue_path=_resolve_path(
            root,
            catalogue_value,
            "catalogue",
        ),

        farmer_path=_resolve_path(
            root,
            farmer_value,
            "farmer",
        ),

        output_dir=_resolve_path(
            root,
            output_value,
            "output",
        ),

        log_dir=_resolve_path(
            root,
            log_value,
            "logs",
        ),

        backup_dir=_resolve_path(
            root,
            backup_value,
            "backups",
        ),
    )
