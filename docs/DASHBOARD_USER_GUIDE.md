# Dashboard User Guide

## 1. Overview

The Intelligent Product Catalogue and Inventory Synchronization System provides a Streamlit-based dashboard for reviewing product update proposals.

The dashboard allows users to inspect proposed catalogue changes, approve or reject proposals, and export approved updates.

The application follows a manual approval process to prevent unintended modifications to the original product catalogue.

## 2. Starting the Dashboard

Open a terminal in the project root and execute:

```cmd
uv run streamlit run ui/review_app.py
```

Streamlit starts the local web application and displays its URL in the terminal.

Open the displayed URL in your browser.

## 3. Dashboard Workflow

The general review process is:

1. Load generated update proposals.
2. Inspect product matching information.
3. Review proposed price or stock changes.
4. Approve or reject proposals.
5. Export approved changes.
6. Inspect generated reports and audit information.

## 4. Reviewing Update Proposals

Each proposal contains information that helps users understand the suggested change.

Review the available information carefully, including:

- Proposal ID.
- Product name.
- Item code.
- Proposal type.
- Existing value.
- Proposed value.
- Matching status.
- Approval status.

Do not approve a proposal if the product identity or proposed values are uncertain.

## 5. Approving Proposals

Before approval:

1. Verify the product name and item code.
2. Check the existing catalogue value.
3. Review the proposed value.
4. Verify unit compatibility for stock updates.
5. Approve only proposals that are correct.

Approval authorizes the corresponding proposal for export. It does not mean that every generated proposal should be accepted.

## 6. Rejecting Proposals

Reject a proposal when:

- The product match is incorrect.
- The proposed price is incorrect.
- The stock quantity is inconsistent.
- The units are incompatible.
- The proposal is ambiguous.
- The proposed update is not required.

Rejected proposals must not be included in the approved catalogue export.

## 7. Stock Update Safety

Stock updates require particular attention.

Before approving a stock proposal:

- Verify the delivered quantity.
- Confirm the unit of measurement.
- Confirm that the delivered quantity is compatible with the catalogue stock unit.
- Do not assume that pieces, bundles, kilograms, or packs are interchangeable.

The system should not automatically apply an unverified unit conversion.

## 8. Exporting Approved Changes

After reviewing proposals:

1. Confirm the approval status.
2. Use the dashboard's export functionality.
3. Check the export result.
4. Locate the generated Excel workbook in the configured output directory.
5. Inspect the exported data before using it operationally.

The original catalogue workbook must remain unchanged.

## 9. Reports and Audit Information

The application generates reports and execution records that help users track processing activity.

These may include:

- Matching reports.
- Unmatched product reports.
- Update proposal information.
- Execution summaries.
- Audit reports.
- Execution history.

Use these reports to investigate unexpected matches or rejected proposals.

## 10. Important Safety Rules

- Never approve a proposal without reviewing it.
- Do not approve ambiguous product matches automatically.
- Verify units before accepting stock changes.
- Keep original Excel files unchanged.
- Do not overwrite existing reports.
- Keep backup files available.
- Review audit records after exporting changes.

## 11. Troubleshooting

### Dashboard does not start

Verify that dependencies are installed and run:

```cmd
uv run streamlit run ui/review_app.py
```

### No proposals are displayed

Check that the end-to-end workflow has completed successfully and that the dashboard is reading the expected proposal data.

### Export fails

Check the application logs, output directory permissions, and whether the destination file already exists.

### A proposal appears incorrect

Reject the proposal and investigate the matching report and input data.

---

**Documentation:** Dashboard User Guide  
**Application:** Intelligent Product Catalogue and Inventory Synchronization System