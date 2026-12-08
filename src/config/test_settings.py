
import pytest
import zipfile

from openpyxl import Workbook

import src.config.settings as settings_module

from src.config.settings import (
    ConfigurationError,
    load_settings,
)


# -------------------------------------------------
# Fixtures
# -------------------------------------------------

@pytest.fixture
def clean_environment(monkeypatch):
    """Remove configuration environment variables during tests."""

    variables = [
        "APP_ENV",
        "APP_DEBUG",
        "LOG_LEVEL",
        "CATALOGUE_PATH",
        "FARMER_PATH",
        "OUTPUT_DIR",
        "LOG_DIR",
        "BACKUP_DIR",
    ]

    for variable in variables:
        monkeypatch.delenv(variable, raising=False)


# -------------------------------------------------
# Helper Functions
# -------------------------------------------------

def create_project(tmp_path):
    """Create a temporary project structure."""

    (tmp_path / "config").mkdir()
    (tmp_path / "input").mkdir()

    (tmp_path / "input" / "catalogue.xlsx").touch()
    (tmp_path / "input" / "farmer.xlsx").touch()

    return tmp_path


def create_valid_input_files(root):
    """Create non-empty input files for validation tests."""

    catalogue = root / "input" / "product_catalogue.xlsx"
    farmer = root / "input" / "farmer_extract.xlsx"

    catalogue.write_bytes(b"catalogue test content")
    farmer.write_bytes(b"farmer test content")

    return catalogue, farmer


def create_valid_excel_workbooks(root):
    """Create actual Excel workbooks with required worksheets."""

    catalogue_path = (
        root / "input" / "product_catalogue.xlsx"
    )

    farmer_path = (
        root / "input" / "farmer_extract.xlsx"
    )

    catalogue = Workbook()
    catalogue.active.title = "Products"
    catalogue.save(catalogue_path)
    catalogue.close()

    farmer = Workbook()
    farmer.active.title = "Product Orders"
    farmer.save(farmer_path)
    farmer.close()

    return catalogue_path, farmer_path

# -------------------------------------------------
# Existing Configuration Tests
# -------------------------------------------------

def test_load_default_settings(tmp_path, clean_environment):
    root = create_project(tmp_path)

    settings = load_settings(root)

    assert settings.environment == "development"
    assert settings.debug is False
    assert settings.log_level == "INFO"

    assert settings.catalogue_path == (
        root / "input" / "product_catalogue.xlsx"
    ).resolve()

    assert settings.farmer_path == (
        root / "input" / "farmer_extract.xlsx"
    ).resolve()


def test_yaml_settings_are_loaded(tmp_path, clean_environment):
    root = create_project(tmp_path)

    settings_file = root / "config" / "settings.yaml"

    settings_file.write_text(
        """
environment: testing
debug: true
log_level: DEBUG

paths:
  catalogue: input/catalogue.xlsx
  farmer: input/farmer.xlsx
  output: test_output
  logs: test_logs
  backups: test_backups
""",
        encoding="utf-8",
    )

    settings = load_settings(root)

    assert settings.environment == "testing"
    assert settings.debug is True
    assert settings.log_level == "DEBUG"

    assert settings.catalogue_path == (
        root / "input" / "catalogue.xlsx"
    ).resolve()

    assert settings.output_dir == (
        root / "test_output"
    ).resolve()


def test_environment_variables_override_yaml(
    tmp_path,
    clean_environment,
    monkeypatch,
):
    root = create_project(tmp_path)

    (root / "config" / "settings.yaml").write_text(
        """
environment: development
debug: false
log_level: INFO
""",
        encoding="utf-8",
    )

    monkeypatch.setenv("APP_ENV", "testing")
    monkeypatch.setenv("APP_DEBUG", "true")
    monkeypatch.setenv("LOG_LEVEL", "WARNING")

    settings = load_settings(root)

    assert settings.environment == "testing"
    assert settings.debug is True
    assert settings.log_level == "WARNING"


def test_invalid_environment_is_rejected(
    tmp_path,
    clean_environment,
    monkeypatch,
):
    root = create_project(tmp_path)

    monkeypatch.setenv("APP_ENV", "invalid")

    with pytest.raises(ConfigurationError):
        load_settings(root)


def test_invalid_log_level_is_rejected(
    tmp_path,
    clean_environment,
    monkeypatch,
):
    root = create_project(tmp_path)

    monkeypatch.setenv("LOG_LEVEL", "TRACE")

    with pytest.raises(ConfigurationError):
        load_settings(root)


def test_invalid_boolean_is_rejected(
    tmp_path,
    clean_environment,
    monkeypatch,
):
    root = create_project(tmp_path)

    monkeypatch.setenv("APP_DEBUG", "sometimes")

    with pytest.raises(ConfigurationError):
        load_settings(root)


def test_missing_input_files_are_rejected(
    tmp_path,
    clean_environment,
):
    root = tmp_path

    (root / "config").mkdir()
    (root / "input").mkdir()

    settings = load_settings(root)

    with pytest.raises(
        ConfigurationError,
        match="Required input file",
    ):
        settings.validate_input_files()


def test_runtime_directories_are_created(
    tmp_path,
    clean_environment,
):
    root = create_project(tmp_path)

    settings = load_settings(root)

    settings.ensure_runtime_directories()

    assert settings.output_dir.is_dir()
    assert settings.log_dir.is_dir()
    assert settings.backup_dir.is_dir()


def test_invalid_yaml_is_rejected(
    tmp_path,
    clean_environment,
):
    root = create_project(tmp_path)

    (root / "config" / "settings.yaml").write_text(
        "environment: [development",
        encoding="utf-8",
    )

    with pytest.raises(ConfigurationError):
        load_settings(root)


def test_invalid_paths_configuration_is_rejected(
    tmp_path,
    clean_environment,
):
    root = create_project(tmp_path)

    (root / "config" / "settings.yaml").write_text(
        """
paths: invalid
""",
        encoding="utf-8",
    )

    with pytest.raises(ConfigurationError):
        load_settings(root)


# -------------------------------------------------
# Module 15.5.1: Secure Input File Validation Tests
# -------------------------------------------------

def test_valid_input_files_are_accepted(
    tmp_path,
    clean_environment,
):
    """Both valid, non-empty XLSX files should pass validation."""

    root = create_project(tmp_path)

    create_valid_input_files(root)

    settings = load_settings(root)

    settings.validate_input_files()


def test_unsupported_input_extension_is_rejected(
    tmp_path,
    clean_environment,
    monkeypatch,
):
    """CSV files must not be accepted as Excel input files."""

    root = create_project(tmp_path)

    create_valid_input_files(root)

    csv_file = root / "input" / "catalogue.csv"
    csv_file.write_text(
        "product_id,product_name\n1,Test",
        encoding="utf-8",
    )

    monkeypatch.setenv(
        "CATALOGUE_PATH",
        str(csv_file),
    )

    settings = load_settings(root)

    with pytest.raises(
        ConfigurationError,
        match="Unsupported file extension",
    ):
        settings.validate_input_files()


def test_empty_input_file_is_rejected(
    tmp_path,
    clean_environment,
):
    """An empty Excel file must be rejected."""

    root = create_project(tmp_path)

    catalogue, farmer = create_valid_input_files(root)

    catalogue.write_bytes(b"")

    settings = load_settings(root)

    with pytest.raises(
        ConfigurationError,
        match="Input file is empty",
    ):
        settings.validate_input_files()


def test_oversized_input_file_is_rejected(
    tmp_path,
    clean_environment,
    monkeypatch,
):
    """Files exceeding the configured size limit must be rejected."""

    root = create_project(tmp_path)

    catalogue, farmer = create_valid_input_files(root)

    # Use a small test limit instead of creating a 50 MB file.
    monkeypatch.setattr(
        settings_module,
        "MAX_INPUT_FILE_SIZE_BYTES",
        10,
    )

    catalogue.write_bytes(b"A" * 11)

    settings = load_settings(root)

    with pytest.raises(
        ConfigurationError,
        match="maximum allowed size",
    ):
        settings.validate_input_files()


def test_input_file_outside_project_is_rejected(
    tmp_path,
    clean_environment,
    monkeypatch,
):
    """Input files outside the project root must be rejected."""

    root = create_project(tmp_path)

    create_valid_input_files(root)

    outside_file = tmp_path.parent / (
        f"{tmp_path.name}_outside_catalogue.xlsx"
    )

    outside_file.write_bytes(b"outside project data")

    monkeypatch.setenv(
        "CATALOGUE_PATH",
        str(outside_file),
    )

    settings = load_settings(root)

    try:
        with pytest.raises(
            ConfigurationError,
            match="outside the project directory",
        ):
            settings.validate_input_files()

    finally:
        outside_file.unlink(missing_ok=True)


def test_directory_instead_of_input_file_is_rejected(
    tmp_path,
    clean_environment,
    monkeypatch,
):
    """A directory with an XLSX extension must not be accepted."""

    root = create_project(tmp_path)

    create_valid_input_files(root)

    directory_path = root / "input" / "fake_catalogue.xlsx"
    directory_path.mkdir()

    monkeypatch.setenv(
        "CATALOGUE_PATH",
        str(directory_path),
    )

    settings = load_settings(root)

    with pytest.raises(
        ConfigurationError,
        match="not a regular file",
    ):
        settings.validate_input_files()



# -------------------------------------------------
# Module 15.5.2: Excel Workbook Validation Tests
# -------------------------------------------------

def test_valid_excel_workbooks_are_accepted(
    tmp_path,
    clean_environment,
):
    """Valid Excel workbooks with required sheets must pass."""

    root = create_project(tmp_path)

    catalogue, farmer = create_valid_excel_workbooks(root)

    original_catalogue = catalogue.read_bytes()
    original_farmer = farmer.read_bytes()

    settings = load_settings(root)

    settings.validate_input_files()
    settings.validate_excel_workbooks()

    # Original workbooks must remain unchanged.
    assert catalogue.read_bytes() == original_catalogue
    assert farmer.read_bytes() == original_farmer


def test_non_excel_content_is_rejected(
    tmp_path,
    clean_environment,
):
    """A renamed text file must not be accepted as XLSX."""

    root = create_project(tmp_path)

    catalogue, farmer = create_valid_excel_workbooks(root)

    catalogue.write_bytes(
        b"This is not a real Excel workbook."
    )

    settings = load_settings(root)

    settings.validate_input_files()

    with pytest.raises(
        ConfigurationError,
        match="not a valid XLSX",
    ):
        settings.validate_excel_workbooks()


def test_missing_required_worksheet_is_rejected(
    tmp_path,
    clean_environment,
):
    """A workbook without the required worksheet must fail."""

    root = create_project(tmp_path)

    catalogue_path = (
        root / "input" / "product_catalogue.xlsx"
    )

    farmer_path = (
        root / "input" / "farmer_extract.xlsx"
    )

    catalogue = Workbook()
    catalogue.active.title = "Wrong Sheet"
    catalogue.save(catalogue_path)
    catalogue.close()

    farmer = Workbook()
    farmer.active.title = "Product Orders"
    farmer.save(farmer_path)
    farmer.close()

    settings = load_settings(root)

    settings.validate_input_files()

    with pytest.raises(
        ConfigurationError,
        match="Required worksheet",
    ):
        settings.validate_excel_workbooks()


def test_missing_excel_components_are_rejected(
    tmp_path,
    clean_environment,
):
    """A ZIP archive without Excel components must fail."""

    root = create_project(tmp_path)

    catalogue, farmer = create_valid_excel_workbooks(root)

    # Replace the catalogue workbook with an unrelated ZIP archive.
    with zipfile.ZipFile(
        catalogue,
        mode="w",
    ) as archive:
        archive.writestr(
            "dummy.txt",
            "This is not an Excel workbook.",
        )

    settings = load_settings(root)

    settings.validate_input_files()

    with pytest.raises(
        ConfigurationError,
        match="missing required Excel components",
    ):
        settings.validate_excel_workbooks()


def test_malformed_excel_xml_is_rejected(
    tmp_path,
    clean_environment,
):
    """Malformed workbook XML must be rejected."""

    root = create_project(tmp_path)

    catalogue, farmer = create_valid_excel_workbooks(root)

    # Create a ZIP archive with malformed Excel XML.
    with zipfile.ZipFile(
        catalogue,
        mode="w",
    ) as archive:

        archive.writestr(
            "[Content_Types].xml",
            "<Types>",
        )

        archive.writestr(
            "xl/workbook.xml",
            "<workbook>",
        )

    settings = load_settings(root)

    settings.validate_input_files()

    with pytest.raises(
        ConfigurationError,
        match="Excel workbook validation failed",
    ):
        settings.validate_excel_workbooks()
