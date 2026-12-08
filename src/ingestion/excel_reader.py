
import logging
from pathlib import Path
from typing import Union

import pandas as pd


# Configure logger
logger = logging.getLogger(__name__)


class ExcelReaderError(Exception):
    """Custom exception for Excel reading errors."""
    pass


def get_excel_engine(file_path: Union[str, Path]) -> str:
    """
    Detect Excel format using the file's internal binary signature.
    """

    file_path = Path(file_path)

    with open(file_path, "rb") as file:
        signature = file.read(8)

    # XLSX format
    if signature.startswith(b"PK\x03\x04"):
        return "openpyxl"

    # Legacy XLS format
    if signature.startswith(bytes.fromhex("D0CF11E0A1B11AE1")):
        return "xlrd"

    raise ExcelReaderError(
        f"Unsupported or invalid Excel file: {file_path.name}"
    )


def validate_file(file_path: Union[str, Path]) -> Path:
    """
    Validate file existence and Excel format.
    """

    file_path = Path(file_path)

    if not file_path.exists():
        raise FileNotFoundError(
            f"Excel file not found: {file_path}"
        )

    if not file_path.is_file():
        raise ExcelReaderError(
            f"Path is not a file: {file_path}"
        )

    get_excel_engine(file_path)

    return file_path


def read_excel_file(
    file_path: Union[str, Path],
    sheet_name: Union[str, int] = 0
) -> pd.DataFrame:
    """
    Read a single worksheet from an Excel file.
    """

    try:
        file_path = validate_file(file_path)
        engine = get_excel_engine(file_path)

        logger.info("Reading file: %s", file_path.name)

        dataframe = pd.read_excel(
            file_path,
            sheet_name=sheet_name,
            engine=engine,
            dtype=object
        )

        logger.info(
            "Loaded %s rows and %s columns",
            len(dataframe),
            len(dataframe.columns)
        )

        return dataframe

    except (FileNotFoundError, ExcelReaderError):
        raise

    except Exception as error:
        logger.exception("Excel reading failed")

        raise ExcelReaderError(
            f"Could not read {file_path}: {error}"
        ) from error


def read_all_sheets(
    file_path: Union[str, Path]
) -> dict[str, pd.DataFrame]:
    """
    Read all worksheets from an Excel file.
    """

    try:
        file_path = validate_file(file_path)
        engine = get_excel_engine(file_path)

        sheets = pd.read_excel(
            file_path,
            sheet_name=None,
            engine=engine,
            dtype=object
        )

        logger.info(
            "Loaded %s worksheets from %s",
            len(sheets),
            file_path.name
        )

        return sheets

    except (FileNotFoundError, ExcelReaderError):
        raise

    except Exception as error:
        logger.exception("Failed to read worksheets")

        raise ExcelReaderError(
            f"Could not read worksheets from {file_path}: {error}"
        ) from error


def get_excel_metadata(
    file_path: Union[str, Path]
) -> dict:
    """
    Retrieve Excel file metadata.
    """

    try:
        file_path = validate_file(file_path)
        engine = get_excel_engine(file_path)

        with pd.ExcelFile(
            file_path,
            engine=engine
        ) as workbook:

            metadata = {
                "file_name": file_path.name,
                "file_path": str(file_path.resolve()),
                "file_extension": file_path.suffix.lower(),
                "actual_engine": engine,
                "sheet_count": len(workbook.sheet_names),
                "sheet_names": workbook.sheet_names
            }

        return metadata

    except (FileNotFoundError, ExcelReaderError):
        raise

    except Exception as error:
        logger.exception("Metadata retrieval failed")

        raise ExcelReaderError(
            f"Could not retrieve metadata: {error}"
        ) from error
