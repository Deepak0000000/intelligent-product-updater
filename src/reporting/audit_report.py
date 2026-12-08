
import os
import tempfile
from pathlib import Path

import pandas as pd
from openpyxl import load_workbook


class AuditReportError(Exception):
    """Raised when audit report generation or export fails."""


class AuditReport:
    """
    Generates structured audit reports using records
    collected by the existing AuditLogger.

    Export safety:
    - Uses a temporary workbook.
    - Verifies the workbook before publication.
    - Never overwrites an existing output file.
    - Publishes atomically.
    - Cleans temporary files after failures.
    """

    REPORT_COLUMNS = [
        "audit_id",
        "timestamp",
        "event_type",
        "transaction_id",
        "proposal_id",
        "item_code",
        "product_name",
        "update_type",
        "previous_value",
        "new_value",
        "approval_status",
        "execution_status",
        "reason",
    ]

    def _get_records(self, audit_logger):
        if not hasattr(audit_logger, "get_records"):
            raise AuditReportError(
                "The supplied object must provide get_records()."
            )

        try:
            records = audit_logger.get_records()
        except Exception as exc:
            raise AuditReportError(
                f"Unable to retrieve audit records: {exc}"
            ) from exc

        if isinstance(records, pd.DataFrame):
            return records.copy(deep=True)

        if records is None:
            return pd.DataFrame(columns=self.REPORT_COLUMNS)

        if not isinstance(records, list):
            raise AuditReportError(
                "Audit records must be a list or DataFrame."
            )

        return pd.DataFrame(records)

    def generate_report(self, audit_logger):
        """
        Generate a normalized audit DataFrame.

        Missing optional fields are represented as empty values.
        The original audit logger records are not modified.
        """
        records = self._get_records(audit_logger)

        if records.empty:
            return pd.DataFrame(columns=self.REPORT_COLUMNS)

        missing_columns = [
            column
            for column in self.REPORT_COLUMNS
            if column not in records.columns
        ]

        for column in missing_columns:
            records[column] = None

        report = records[self.REPORT_COLUMNS].copy(deep=True)

        return report.reset_index(drop=True)

    def filter_report(
        self,
        report,
        proposal_id=None,
        item_code=None,
        transaction_id=None,
        execution_status=None,
        event_type=None,
    ):
        """Filter audit records without modifying the original report."""
        if not isinstance(report, pd.DataFrame):
            raise AuditReportError(
                "Report must be a pandas DataFrame."
            )

        result = report.copy(deep=True)

        filters = {
            "proposal_id": proposal_id,
            "item_code": item_code,
            "transaction_id": transaction_id,
            "execution_status": execution_status,
            "event_type": event_type,
        }

        for column, value in filters.items():
            if value is not None:
                result = result[
                    result[column].astype(str) == str(value)
                ]

        return result.reset_index(drop=True)

    def get_summary(self, report):
        """Generate an audit activity summary."""
        if not isinstance(report, pd.DataFrame):
            raise AuditReportError(
                "Report must be a pandas DataFrame."
            )

        if not set(self.REPORT_COLUMNS).issubset(report.columns):
            raise AuditReportError(
                "Report does not contain the required audit columns."
            )

        execution_status = (
            report["execution_status"]
            .fillna("")
            .astype(str)
            .str.upper()
        )

        event_type = (
            report["event_type"]
            .fillna("")
            .astype(str)
            .str.upper()
        )

        approval_status = (
            report["approval_status"]
            .fillna("")
            .astype(str)
            .str.upper()
        )

        return {
            "total_events": len(report),
            "total_transactions": int(
                report["transaction_id"].dropna().nunique()
            ),
            "total_proposals": int(
                report["proposal_id"].dropna().nunique()
            ),
            "updates_applied": int(
                (execution_status == "APPLIED").sum()
            ),
            "updates_skipped": int(
                (execution_status == "SKIPPED").sum()
            ),
            "updates_rejected": int(
                (execution_status == "REJECTED").sum()
            ),
            "updates_failed": int(
                (execution_status == "FAILED").sum()
            ),
            "approved_events": int(
                (approval_status == "APPROVED").sum()
            ),
            "rolled_back_transactions": int(
                (event_type == "TRANSACTION_ROLLED_BACK").sum()
            ),
        }

    @staticmethod
    def _publish_without_overwrite(temporary_path, output_path):
        """Atomically publish without replacing an existing destination."""
        try:
            os.link(temporary_path, output_path)

        except FileExistsError as exc:
            raise AuditReportError(
                f"Output file already exists. Refusing to overwrite: "
                f"{output_path}"
            ) from exc

        except OSError as exc:
            raise AuditReportError(
                f"Could not safely publish audit report: {exc}"
            ) from exc

        try:
            temporary_path.unlink()
        except OSError:
            # Publication already succeeded. A leftover temporary
            # filename does not affect the published report.
            pass

    def export_report(self, report, output_path):
        """
        Export audit records and a summary to an Excel workbook.

        The output file is published only after successful verification.
        Existing output files are never overwritten.
        """
        if not isinstance(report, pd.DataFrame):
            raise AuditReportError(
                "Report must be a pandas DataFrame."
            )

        if not set(self.REPORT_COLUMNS).issubset(report.columns):
            raise AuditReportError(
                "Report does not contain the required audit columns."
            )

        output_path = Path(output_path).resolve()

        if output_path.suffix.lower() != ".xlsx":
            raise AuditReportError(
                "Audit report output must use the .xlsx extension."
            )

        if output_path.exists():
            raise AuditReportError(
                f"Output file already exists: {output_path}"
            )

        temporary_path = None

        try:
            output_path.parent.mkdir(
                parents=True,
                exist_ok=True,
            )

            summary = self.get_summary(report)

            file_descriptor, temporary_name = tempfile.mkstemp(
                suffix=".xlsx",
                prefix="audit_report_",
                dir=output_path.parent,
            )

            os.close(file_descriptor)
            temporary_path = Path(temporary_name)

            with pd.ExcelWriter(
                temporary_path,
                engine="openpyxl",
            ) as writer:
                report.to_excel(
                    writer,
                    sheet_name="Audit Records",
                    index=False,
                )

                summary_df = pd.DataFrame(
                    [
                        {"metric": key, "value": value}
                        for key, value in summary.items()
                    ]
                )

                summary_df.to_excel(
                    writer,
                    sheet_name="Audit Summary",
                    index=False,
                )

            # Verify workbook structure and exported record count.
            check_workbook = load_workbook(
                temporary_path,
                read_only=True,
                data_only=False,
            )

            try:
                required_sheets = {
                    "Audit Records",
                    "Audit Summary",
                }

                if not required_sheets.issubset(
                    set(check_workbook.sheetnames)
                ):
                    raise AuditReportError(
                        "Audit export verification failed: "
                        "required worksheets are missing."
                    )

                check_sheet = check_workbook["Audit Records"]

                exported_rows = check_sheet.max_row - 1

                if exported_rows != len(report):
                    raise AuditReportError(
                        "Audit export verification failed: "
                        "record count does not match."
                    )

                if check_sheet.max_column != len(self.REPORT_COLUMNS):
                    raise AuditReportError(
                        "Audit export verification failed: "
                        "column count does not match."
                    )

            finally:
                check_workbook.close()

            self._publish_without_overwrite(
                temporary_path,
                output_path,
            )

            temporary_path = None

            return {
                "status": "SUCCESS",
                "output_file": str(output_path),
                "total_events": len(report),
                "summary": summary,
                "export_verified": True,
            }

        except AuditReportError:
            raise

        except Exception as exc:
            raise AuditReportError(
                f"Unable to export audit report: {exc}"
            ) from exc

        finally:
            if temporary_path is not None and temporary_path.exists():
                try:
                    temporary_path.unlink()
                except OSError:
                    pass
