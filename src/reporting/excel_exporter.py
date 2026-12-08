
import math
import os
import tempfile
from pathlib import Path

import pandas as pd
from openpyxl import load_workbook


class ExcelExportError(Exception):
    """Raised when an Excel export operation fails."""


class ExcelExporter:
    """
    Safely exports explicitly approved catalogue proposals
    into a separate Excel workbook.

    Safety features:
    - Original workbook is never modified.
    - Existing output files are never overwritten.
    - Export uses a temporary workbook.
    - Temporary workbook is verified before publication.
    - Publication uses an atomic hard-link operation.
    - Temporary files are cleaned up after failures.
    """

    DEFAULT_SHEET_NAME = "Products"

    REQUIRED_COLUMNS = {
        "proposal_id",
        "proposal_type",
        "catalogue_index",
        "item_code",
        "validation_status",
        "approval_status",
        "old_value",
        "new_value",
        "sale_price",
        "mrp",
        "current_stock",
        "proposed_stock",
        "stock_unit",
        "delivered_unit",
    }

    def _validate_input(
        self,
        input_path,
        output_path,
        proposals,
        approved_proposal_ids,
    ):
        input_path = Path(input_path).resolve()
        output_path = Path(output_path).resolve()

        if not input_path.exists():
            raise ExcelExportError(
                f"Input workbook not found: {input_path}"
            )

        if not input_path.is_file():
            raise ExcelExportError(
                f"Input path is not a file: {input_path}"
            )

        if input_path == output_path:
            raise ExcelExportError(
                "Output path cannot be the original input workbook."
            )

        # Prevent accidental overwriting of existing output.
        if output_path.exists():
            raise ExcelExportError(
                f"Output file already exists. Refusing to overwrite: "
                f"{output_path}"
            )

        if not isinstance(proposals, pd.DataFrame):
            raise ExcelExportError(
                "Proposals must be a pandas DataFrame."
            )

        if proposals.empty:
            raise ExcelExportError("No proposals were provided.")

        missing = self.REQUIRED_COLUMNS - set(proposals.columns)

        if missing:
            raise ExcelExportError(
                f"Missing proposal columns: {sorted(missing)}"
            )

        if proposals["proposal_id"].isna().any():
            raise ExcelExportError("Proposal IDs cannot be empty.")

        if proposals["proposal_id"].duplicated().any():
            raise ExcelExportError("Duplicate proposal IDs detected.")

        if isinstance(approved_proposal_ids, str):
            raise ExcelExportError(
                "Approved proposal IDs must be supplied as a collection."
            )

        try:
            approved_ids = list(approved_proposal_ids)
        except TypeError as exc:
            raise ExcelExportError(
                "Approved proposal IDs must be iterable."
            ) from exc

        try:
            if len(approved_ids) != len(set(approved_ids)):
                raise ExcelExportError(
                    "Duplicate approved proposal IDs detected."
                )
        except TypeError as exc:
            raise ExcelExportError(
                "Approved proposal IDs must be hashable strings."
            ) from exc

        if any(
            not isinstance(value, str) or not value.strip()
            for value in approved_ids
        ):
            raise ExcelExportError(
                "Approved proposal IDs must be nonempty strings."
            )

        known_ids = set(proposals["proposal_id"].astype(str))
        unknown_ids = set(approved_ids) - known_ids

        if unknown_ids:
            raise ExcelExportError(
                f"Unknown approved proposal IDs: {sorted(unknown_ids)}"
            )

        return input_path, output_path, approved_ids

    @staticmethod
    def _is_valid_number(value):
        try:
            return (
                value is not None
                and not pd.isna(value)
                and math.isfinite(float(value))
            )
        except (TypeError, ValueError):
            return False

    @classmethod
    def _numbers_equal(cls, first, second):
        if not cls._is_valid_number(first):
            return False

        if not cls._is_valid_number(second):
            return False

        return math.isclose(
            float(first),
            float(second),
            rel_tol=1e-9,
            abs_tol=1e-9,
        )

    @staticmethod
    def _get_headers(worksheet, header_row):
        headers = {}

        for column_number in range(1, worksheet.max_column + 1):
            value = worksheet.cell(
                row=header_row,
                column=column_number,
            ).value

            if value is not None:
                normalized = str(value).strip().lower()

                if normalized in headers:
                    raise ExcelExportError(
                        f"Duplicate worksheet header: {normalized}"
                    )

                headers[normalized] = column_number

        return headers

    @staticmethod
    def _get_cell_value(worksheet, headers, row_number, column_name):
        column_number = headers.get(column_name.lower())

        if column_number is None:
            raise ExcelExportError(
                f"Required Excel column not found: {column_name}"
            )

        return worksheet.cell(
            row=row_number,
            column=column_number,
        ).value

    @staticmethod
    def _set_cell_value(
        worksheet,
        headers,
        row_number,
        column_name,
        value,
    ):
        column_number = headers.get(column_name.lower())

        if column_number is None:
            raise ExcelExportError(
                f"Required Excel column not found: {column_name}"
            )

        worksheet.cell(
            row=row_number,
            column=column_number,
        ).value = value

    def _find_catalogue_row(
        self,
        worksheet,
        headers,
        catalogue_index,
        item_code,
        header_row,
    ):
        try:
            numeric_index = float(catalogue_index)

            if (
                not math.isfinite(numeric_index)
                or not numeric_index.is_integer()
                or numeric_index < 0
            ):
                raise ValueError

            row_number = header_row + 1 + int(numeric_index)

        except (TypeError, ValueError):
            raise ExcelExportError(
                f"Invalid catalogue index: {catalogue_index}"
            )

        if row_number > worksheet.max_row:
            raise ExcelExportError(
                f"Catalogue row is outside the worksheet: {row_number}"
            )

        actual_item_code = self._get_cell_value(
            worksheet,
            headers,
            row_number,
            "item_code",
        )

        if str(actual_item_code).strip() != str(item_code).strip():
            raise ExcelExportError(
                f"Item code mismatch at Excel row {row_number}. "
                f"Expected {item_code}, found {actual_item_code}."
            )

        matching_rows = []

        item_code_column = headers["item_code"]

        for current_row in range(header_row + 1, worksheet.max_row + 1):
            value = worksheet.cell(
                row=current_row,
                column=item_code_column,
            ).value

            if (
                value is not None
                and str(value).strip() == str(item_code).strip()
            ):
                matching_rows.append(current_row)

        if len(matching_rows) != 1:
            raise ExcelExportError(
                f"Item code {item_code} is not unique. "
                f"Found {len(matching_rows)} rows."
            )

        return row_number

    def _apply_price_update(
        self,
        worksheet,
        headers,
        row_number,
        proposal,
    ):
        old_value = proposal["old_value"]

        if not isinstance(old_value, dict):
            raise ExcelExportError(
                "PRICE proposal must contain old_value as a dictionary."
            )

        current_price = self._get_cell_value(
            worksheet, headers, row_number, "price"
        )
        current_mrp = self._get_cell_value(
            worksheet, headers, row_number, "mrp_price"
        )

        if not self._numbers_equal(
            current_price, old_value.get("sale_price")
        ):
            raise ExcelExportError(
                f"Sale price changed since proposal "
                f"{proposal['proposal_id']} was generated."
            )

        if not self._numbers_equal(
            current_mrp, old_value.get("mrp")
        ):
            raise ExcelExportError(
                f"MRP changed since proposal "
                f"{proposal['proposal_id']} was generated."
            )

        new_price = proposal["sale_price"]
        new_mrp = proposal["mrp"]

        if (
            not self._is_valid_number(new_price)
            or not self._is_valid_number(new_mrp)
        ):
            raise ExcelExportError("Invalid proposed price or MRP.")

        if float(new_price) < 0 or float(new_mrp) < 0:
            raise ExcelExportError("Price and MRP cannot be negative.")

        if float(new_price) > float(new_mrp):
            raise ExcelExportError(
                "Sale price cannot be greater than MRP."
            )

        self._set_cell_value(
            worksheet, headers, row_number, "price", new_price
        )
        self._set_cell_value(
            worksheet, headers, row_number, "mrp_price", new_mrp
        )

    def _apply_stock_update(
        self,
        worksheet,
        headers,
        row_number,
        proposal,
    ):
        if (
            str(proposal["stock_unit"]).strip().lower() != "bundle"
            or str(proposal["delivered_unit"]).strip().lower() != "bundle"
        ):
            raise ExcelExportError(
                "Stock updates require bundle units."
            )

        current_stock = self._get_cell_value(
            worksheet, headers, row_number, "stock"
        )

        if not self._numbers_equal(
            current_stock, proposal["current_stock"]
        ):
            raise ExcelExportError(
                f"Stock changed since proposal "
                f"{proposal['proposal_id']} was generated."
            )

        delivered = proposal["new_value"]

        if not self._is_valid_number(current_stock):
            raise ExcelExportError("Current stock is invalid.")

        if not self._is_valid_number(delivered):
            raise ExcelExportError("Proposed stock value is invalid.")

        if float(current_stock) < 0 or float(delivered) <= 0:
            raise ExcelExportError(
                "Current stock must be nonnegative and delivery positive."
            )

        if not self._numbers_equal(
            float(current_stock) + float(proposal["delivered_quantity"]),
            proposal["proposed_stock"],
        ):
            raise ExcelExportError(
                "Proposed stock does not equal current stock plus delivery."
            )

        if not self._numbers_equal(
            delivered, proposal["proposed_stock"]
        ):
            raise ExcelExportError(
                "New stock value does not match proposed stock."
            )

        self._set_cell_value(
            worksheet,
            headers,
            row_number,
            "stock",
            proposal["proposed_stock"],
        )

    @staticmethod
    def _publish_without_overwrite(temporary_path, output_path):
        """
        Atomically publish a completed workbook without replacing
        an existing destination.

        Both paths must be on the same filesystem. The temporary
        workbook is deliberately created in the output directory
        to satisfy this requirement.
        """
        try:
            os.link(temporary_path, output_path)

        except FileExistsError as exc:
            raise ExcelExportError(
                f"Output file already exists. Refusing to overwrite: "
                f"{output_path}"
            ) from exc

        except OSError as exc:
            raise ExcelExportError(
                f"Could not safely publish the Excel export: {exc}"
            ) from exc

        # The destination now references the complete verified file.
        # Remove the temporary filename.
        try:
            temporary_path.unlink()
        except OSError:
            # Publication has succeeded. The remaining temporary
            # filename is harmless and can be cleaned up separately.
            pass

    def export_approved_updates(
        self,
        input_path,
        output_path,
        proposals,
        approved_proposal_ids,
        sheet_name=DEFAULT_SHEET_NAME,
        header_row=1,
    ):
        """
        Export approved proposals into a separate workbook.

        The original input workbook is never overwritten.
        Existing output files are never replaced.
        """
        input_path, output_path, approved_ids = self._validate_input(
            input_path,
            output_path,
            proposals,
            approved_proposal_ids,
        )

        if not approved_ids:
            raise ExcelExportError(
                "No approved proposals were supplied. Nothing to export."
            )

        selected = proposals[
            proposals["proposal_id"].astype(str).isin(approved_ids)
        ].copy()

        for _, proposal in selected.iterrows():
            if proposal["validation_status"] != "READY_FOR_REVIEW":
                raise ExcelExportError(
                    f"Proposal {proposal['proposal_id']} is not valid."
                )

            if proposal["approval_status"] != "APPROVED":
                raise ExcelExportError(
                    f"Proposal {proposal['proposal_id']} "
                    "has not been manually approved."
                )

        if selected["catalogue_index"].isna().any():
            raise ExcelExportError("Catalogue index cannot be empty.")

        selected["_row_key"] = selected["catalogue_index"].astype(str)

        duplicate_fields = selected.duplicated(
            subset=["_row_key", "proposal_type"],
            keep=False,
        )

        if duplicate_fields.any():
            raise ExcelExportError(
                "Multiple proposals target the same catalogue field."
            )

        workbook = None
        temporary_path = None

        try:
            workbook = load_workbook(input_path)

            if sheet_name not in workbook.sheetnames:
                raise ExcelExportError(
                    f"Worksheet not found: {sheet_name}"
                )

            worksheet = workbook[sheet_name]
            headers = self._get_headers(worksheet, header_row)

            for required_header in (
                "item_code", "price", "mrp_price", "stock"
            ):
                if required_header not in headers:
                    raise ExcelExportError(
                        f"Required Excel column not found: {required_header}"
                    )

            applied = []

            for _, proposal in selected.iterrows():
                row_number = self._find_catalogue_row(
                    worksheet,
                    headers,
                    proposal["catalogue_index"],
                    proposal["item_code"],
                    header_row,
                )

                proposal_type = str(
                    proposal["proposal_type"]
                ).strip().upper()

                if proposal_type == "PRICE":
                    self._apply_price_update(
                        worksheet, headers, row_number, proposal
                    )

                elif proposal_type == "STOCK":
                    self._apply_stock_update(
                        worksheet, headers, row_number, proposal
                    )

                else:
                    raise ExcelExportError(
                        f"Unsupported proposal type: {proposal_type}"
                    )

                applied.append({
                    "proposal_id": proposal["proposal_id"],
                    "item_code": proposal["item_code"],
                    "proposal_type": proposal_type,
                    "excel_row": row_number,
                })

            output_path.parent.mkdir(
                parents=True,
                exist_ok=True,
            )

            # Create the temporary workbook in the destination directory.
            # This ensures the final publication stays on the same filesystem.
            file_descriptor, temporary_name = tempfile.mkstemp(
                suffix=".xlsx",
                prefix="catalogue_export_",
                dir=output_path.parent,
            )

            os.close(file_descriptor)
            temporary_path = Path(temporary_name)

            workbook.save(temporary_path)
            workbook.close()
            workbook = None

            # Verify the saved workbook before publishing it.
            check_workbook = load_workbook(
                temporary_path,
                read_only=True,
                data_only=False,
            )

            try:
                if sheet_name not in check_workbook.sheetnames:
                    raise ExcelExportError(
                        "Export verification failed: worksheet missing."
                    )

                check_sheet = check_workbook[sheet_name]

                check_headers = self._get_headers(
                    check_sheet, header_row
                )

                for record in applied:
                    proposal = selected[
                        selected["proposal_id"] == record["proposal_id"]
                    ].iloc[0]

                    row_number = record["excel_row"]

                    if record["proposal_type"] == "PRICE":
                        exported_price = self._get_cell_value(
                            check_sheet,
                            check_headers,
                            row_number,
                            "price",
                        )

                        exported_mrp = self._get_cell_value(
                            check_sheet,
                            check_headers,
                            row_number,
                            "mrp_price",
                        )

                        if not self._numbers_equal(
                            exported_price, proposal["sale_price"]
                        ) or not self._numbers_equal(
                            exported_mrp, proposal["mrp"]
                        ):
                            raise ExcelExportError(
                                f"Price verification failed for "
                                f"{record['proposal_id']}."
                            )

                    else:
                        exported_stock = self._get_cell_value(
                            check_sheet,
                            check_headers,
                            row_number,
                            "stock",
                        )

                        if not self._numbers_equal(
                            exported_stock, proposal["proposed_stock"]
                        ):
                            raise ExcelExportError(
                                f"Stock verification failed for "
                                f"{record['proposal_id']}."
                            )

            finally:
                check_workbook.close()

            # Atomic publication. An existing output is never overwritten,
            # including if another process creates it during this export.
            self._publish_without_overwrite(
                temporary_path,
                output_path,
            )

            temporary_path = None

            return {
                "status": "SUCCESS",
                "input_file": str(input_path),
                "output_file": str(output_path),
                "total_approved_proposals": len(applied),
                "applied_updates": applied,
                "original_file_preserved": True,
                "export_verified": True,
            }

        except ExcelExportError:
            raise

        except Exception as exc:
            raise ExcelExportError(
                f"Excel export failed: {exc}"
            ) from exc

        finally:
            if workbook is not None:
                workbook.close()

            if temporary_path is not None and temporary_path.exists():
                try:
                    temporary_path.unlink()
                except OSError:
                    pass
