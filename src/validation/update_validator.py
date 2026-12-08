
"""
Update Validator

Validates proposed catalogue changes before approval
and verifies exported Excel workbooks.

Stock is always stored as bundle counts.
Only exact product matches can be considered.
Validation does not apply changes to the catalogue.
"""

import math
from pathlib import Path

from openpyxl import load_workbook


class UpdateValidationError(Exception):
    """Raised when update validation cannot be performed."""


class UpdateValidator:

    @staticmethod
    def _number(value, field):
        try:
            number = float(value)
        except (TypeError, ValueError):
            raise UpdateValidationError(
                f"{field} must be a valid number."
            )

        if not math.isfinite(number):
            raise UpdateValidationError(
                f"{field} must be finite."
            )

        return number

    @staticmethod
    def _missing(value):
        if value is None:
            return True

        try:
            return bool(value != value)
        except (TypeError, ValueError):
            return False

    @staticmethod
    def _normalize_header(value):
        return str(value).strip().lower().replace(" ", "_")

    @staticmethod
    def _same_value(first, second):
        if first is None and second is None:
            return True

        if isinstance(first, (int, float)) and isinstance(
            second, (int, float)
        ):
            return math.isclose(
                float(first),
                float(second),
                rel_tol=1e-9,
                abs_tol=1e-9,
            )

        return first == second

    def validate_stock_update(self, update):
        if not isinstance(update, dict):
            raise UpdateValidationError(
                "Stock update must be a dictionary."
            )

        issues = []

        if update.get("match_status") != "EXACT_MATCH":
            issues.append(
                "Only EXACT_MATCH records can be updated."
            )

        item_code = update.get("item_code")

        if self._missing(item_code) or not str(item_code).strip():
            issues.append("Item code is missing.")

        try:
            current_stock = self._number(
                update.get("current_stock"),
                "Current stock",
            )
            delivered = self._number(
                update.get("delivered_quantity"),
                "Delivered quantity",
            )
            proposed = self._number(
                update.get("proposed_stock"),
                "Proposed stock",
            )

            if current_stock < 0:
                issues.append("Current stock cannot be negative.")

            if delivered <= 0:
                issues.append(
                    "Delivered quantity must be greater than zero."
                )

            if proposed < 0:
                issues.append("Proposed stock cannot be negative.")

            if (
                current_stock >= 0
                and delivered > 0
                and proposed >= 0
                and not math.isclose(
                    proposed,
                    current_stock + delivered,
                    rel_tol=1e-9,
                    abs_tol=1e-9,
                )
            ):
                issues.append(
                    "Proposed stock does not equal current stock "
                    "plus delivered quantity."
                )

        except UpdateValidationError as error:
            issues.append(str(error))

        stock_unit = str(
            update.get("stock_unit", "")
        ).strip().lower()

        delivered_unit = str(
            update.get("delivered_unit", "")
        ).strip().lower()

        if stock_unit not in ("bundle", "bundles"):
            issues.append(
                "Catalogue stock must be measured in bundles."
            )

        if delivered_unit not in ("bundle", "bundles"):
            issues.append(
                "Delivered quantity must be measured in bundles "
                "to update bundle stock."
            )

        if issues:
            return {
                "status": "REJECTED",
                "approved_for_review": False,
                "issues": issues,
            }

        return {
            "status": "READY_FOR_REVIEW",
            "approved_for_review": True,
            "issues": [],
            "message": (
                "Stock proposal is valid. Manual approval is "
                "still required before applying the update."
            ),
        }

    def validate_price_update(self, update):
        if not isinstance(update, dict):
            raise UpdateValidationError(
                "Price update must be a dictionary."
            )

        issues = []

        if update.get("match_status") != "EXACT_MATCH":
            issues.append(
                "Only EXACT_MATCH records can receive price updates."
            )

        item_code = update.get("item_code")

        if self._missing(item_code) or not str(item_code).strip():
            issues.append("Item code is missing.")

        try:
            sale_price = self._number(
                update.get("sale_price"),
                "Sale price",
            )
            mrp = self._number(
                update.get("mrp"),
                "MRP",
            )

            if sale_price < 0:
                issues.append("Sale price cannot be negative.")

            if mrp < 0:
                issues.append("MRP cannot be negative.")

            if sale_price >= 0 and mrp >= 0 and sale_price > mrp:
                issues.append("Sale price cannot exceed MRP.")

        except UpdateValidationError as error:
            issues.append(str(error))

        if issues:
            return {
                "status": "REJECTED",
                "approved_for_review": False,
                "issues": issues,
            }

        return {
            "status": "READY_FOR_REVIEW",
            "approved_for_review": True,
            "issues": [],
            "message": (
                "Price proposal is valid. Manual approval is "
                "still required before applying the update."
            ),
        }

    def validate_exported_workbook(
        self,
        input_path,
        output_path,
        proposals,
        approved_proposal_ids,
        sheet_name="Products",
        header_row=1,
    ):
        """
        Verify an exported workbook against the original workbook
        and explicitly approved proposals.

        Checks:
        - Both workbooks exist and can be opened.
        - Required worksheet and columns exist.
        - Approved proposal values appear in the exported workbook.
        - Item codes are unique for updated records.
        - No cells outside approved update targets have changed.
        - The original workbook remains unchanged during validation.

        catalogue_index is assumed to be a zero-based DataFrame index
        aligned with the original worksheet data rows.
        """

        issues = []

        input_path = Path(input_path)
        output_path = Path(output_path)

        if not input_path.is_file():
            raise UpdateValidationError(
                f"Original workbook not found: {input_path}"
            )

        if not output_path.is_file():
            raise UpdateValidationError(
                f"Exported workbook not found: {output_path}"
            )

        if input_path.resolve() == output_path.resolve():
            raise UpdateValidationError(
                "Original and exported workbook paths must differ."
            )

        if not hasattr(proposals, "iterrows"):
            raise UpdateValidationError(
                "Proposals must be a pandas DataFrame."
            )

        if not isinstance(approved_proposal_ids, (list, tuple, set)):
            raise UpdateValidationError(
                "Approved proposal IDs must be a list, tuple, or set."
            )

        approved_ids = set(approved_proposal_ids)

        required_proposal_columns = {
            "proposal_id",
            "proposal_type",
            "catalogue_index",
            "item_code",
            "approval_status",
            "sale_price",
            "mrp",
            "proposed_stock",
        }

        missing_columns = (
            required_proposal_columns - set(proposals.columns)
        )

        if missing_columns:
            raise UpdateValidationError(
                "Missing proposal columns: "
                + ", ".join(sorted(missing_columns))
            )

        try:
            original_workbook = load_workbook(
                input_path,
                data_only=False,
            )
            exported_workbook = load_workbook(
                output_path,
                data_only=False,
            )
        except Exception as error:
            raise UpdateValidationError(
                f"Unable to open workbook: {error}"
            )

        try:
            if sheet_name not in original_workbook.sheetnames:
                issues.append(
                    f"Original workbook is missing worksheet: {sheet_name}"
                )

            if sheet_name not in exported_workbook.sheetnames:
                issues.append(
                    f"Exported workbook is missing worksheet: {sheet_name}"
                )

            if issues:
                return self._export_result(issues)

            original_sheet = original_workbook[sheet_name]
            exported_sheet = exported_workbook[sheet_name]

            original_headers = {
                self._normalize_header(
                    original_sheet.cell(header_row, column).value
                ): column
                for column in range(
                    1, original_sheet.max_column + 1
                )
                if original_sheet.cell(header_row, column).value
                is not None
            }

            exported_headers = {
                self._normalize_header(
                    exported_sheet.cell(header_row, column).value
                ): column
                for column in range(
                    1, exported_sheet.max_column + 1
                )
                if exported_sheet.cell(header_row, column).value
                is not None
            }

            required_headers = {
                "item_code",
                "price",
                "mrp_price",
                "stock",
            }

            missing_original = required_headers - set(original_headers)
            missing_exported = required_headers - set(exported_headers)

            if missing_original:
                issues.append(
                    "Original workbook is missing columns: "
                    + ", ".join(sorted(missing_original))
                )

            if missing_exported:
                issues.append(
                    "Exported workbook is missing columns: "
                    + ", ".join(sorted(missing_exported))
                )

            if issues:
                return self._export_result(issues)

            # Check that the exported worksheet has the same dimensions.
            if (
                original_sheet.max_row != exported_sheet.max_row
                or original_sheet.max_column != exported_sheet.max_column
            ):
                issues.append(
                    "Exported worksheet dimensions differ from original."
                )

            # Identify the exact cells that approved proposals may change.
            allowed_cells = set()
            approved_rows = set()

            for _, proposal in proposals.iterrows():
                proposal_id = proposal["proposal_id"]
                proposal_id = str(proposal_id)

                if proposal_id not in approved_ids:
                    continue

                if str(proposal["approval_status"]).upper() != "APPROVED":
                    issues.append(
                        f"{proposal_id}: proposal ID is listed as approved "
                        "but its approval status is not APPROVED."
                    )
                    continue

                proposal_type = str(
                    proposal["proposal_type"]
                ).strip().upper()

                try:
                    catalogue_index = int(
                        self._number(
                            proposal["catalogue_index"],
                            "Catalogue index",
                        )
                    )
                except UpdateValidationError as error:
                    issues.append(f"{proposal_id}: {error}")
                    continue

                if catalogue_index < 0:
                    issues.append(
                        f"{proposal_id}: catalogue index cannot be negative."
                    )
                    continue

                excel_row = header_row + 1 + catalogue_index

                if excel_row > original_sheet.max_row:
                    issues.append(
                        f"{proposal_id}: catalogue index points outside "
                        "the original worksheet."
                    )
                    continue

                item_code = str(proposal["item_code"]).strip()
                item_code_column = original_headers["item_code"]

                original_item_code = original_sheet.cell(
                    excel_row,
                    item_code_column,
                ).value

                if str(original_item_code).strip() != item_code:
                    issues.append(
                        f"{proposal_id}: item code does not match "
                        "the original worksheet row."
                    )
                    continue

                # Duplicate item codes must never be updated.
                matching_rows = [
                    row
                    for row in range(header_row + 1, original_sheet.max_row + 1)
                    if str(
                        original_sheet.cell(
                            row,
                            item_code_column,
                        ).value
                    ).strip() == item_code
                ]

                if len(matching_rows) != 1:
                    issues.append(
                        f"{proposal_id}: item code {item_code} is not unique "
                        "in the original workbook."
                    )
                    continue

                approved_rows.add(excel_row)

                if proposal_type == "PRICE":
                    allowed_cells.add(
                        (excel_row, original_headers["price"])
                    )
                    allowed_cells.add(
                        (excel_row, original_headers["mrp_price"])
                    )

                    expected_price = self._number(
                        proposal["sale_price"],
                        "Approved sale price",
                    )
                    expected_mrp = self._number(
                        proposal["mrp"],
                        "Approved MRP",
                    )

                    actual_price = exported_sheet.cell(
                        excel_row,
                        exported_headers["price"],
                    ).value

                    actual_mrp = exported_sheet.cell(
                        excel_row,
                        exported_headers["mrp_price"],
                    ).value

                    if not self._same_value(
                        actual_price,
                        expected_price,
                    ):
                        issues.append(
                            f"{proposal_id}: exported sale price "
                            "does not match the approved proposal."
                        )

                    if not self._same_value(
                        actual_mrp,
                        expected_mrp,
                    ):
                        issues.append(
                            f"{proposal_id}: exported MRP "
                            "does not match the approved proposal."
                        )

                elif proposal_type == "STOCK":
                    allowed_cells.add(
                        (excel_row, original_headers["stock"])
                    )

                    stock_unit = str(
                        proposal.get("stock_unit", "")
                    ).strip().lower()

                    delivered_unit = str(
                        proposal.get("delivered_unit", "")
                    ).strip().lower()

                    if stock_unit not in ("bundle", "bundles"):
                        issues.append(
                            f"{proposal_id}: stock unit must be bundle."
                        )

                    if delivered_unit not in ("bundle", "bundles"):
                        issues.append(
                            f"{proposal_id}: delivered unit must be bundle."
                        )

                    expected_stock = self._number(
                        proposal["proposed_stock"],
                        "Approved proposed stock",
                    )

                    actual_stock = exported_sheet.cell(
                        excel_row,
                        exported_headers["stock"],
                    ).value

                    if not self._same_value(
                        actual_stock,
                        expected_stock,
                    ):
                        issues.append(
                            f"{proposal_id}: exported stock "
                            "does not match the approved proposal."
                        )

                else:
                    issues.append(
                        f"{proposal_id}: unsupported proposal type "
                        f"{proposal_type}."
                    )

            unknown_approved_ids = approved_ids - {
                str(value) for value in proposals["proposal_id"]
            }

            if unknown_approved_ids:
                issues.append(
                    "Unknown approved proposal IDs: "
                    + ", ".join(sorted(unknown_approved_ids))
                )

            # Verify that no cell outside approved targets was changed.
            max_row = max(
                original_sheet.max_row,
                exported_sheet.max_row,
            )
            max_column = max(
                original_sheet.max_column,
                exported_sheet.max_column,
            )

            for row in range(1, max_row + 1):
                for column in range(1, max_column + 1):
                    if (row, column) in allowed_cells:
                        continue

                    original_value = (
                        original_sheet.cell(row, column).value
                    )
                    exported_value = (
                        exported_sheet.cell(row, column).value
                    )

                    if not self._same_value(
                        original_value,
                        exported_value,
                    ):
                        issues.append(
                            "Unexpected change detected at "
                            f"Excel row {row}, column {column}."
                        )

            return self._export_result(issues)

        finally:
            original_workbook.close()
            exported_workbook.close()

    @staticmethod
    def _export_result(issues):
        if issues:
            return {
                "status": "FAILED",
                "valid": False,
                "issue_count": len(issues),
                "issues": issues,
            }

        return {
            "status": "PASSED",
            "valid": True,
            "issue_count": 0,
            "issues": [],
            "message": (
                "Exported workbook matches the approved proposals. "
                "No unapproved cell changes were detected."
            ),
        }
