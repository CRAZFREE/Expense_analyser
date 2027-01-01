# DEV-04 — HDFC CSV/PDF synthetic preview

**Status: unverified; synthetic-only.** This prototype deliberately does not
subclass/register BaseStatementParser or advertise real HDFC format support.
The column names are a proposed legacy-style layout, not proof of the user's
export. The account token and metadata wrapper are invented for testing.
A real-layout adapter will follow after a faithful anonymized sample is verified.

## Implemented

- CSV UTF-8/UTF-8-BOM, strict quoting and columns; PDF text-based, explicitly
  bordered grid, one transaction table per page, repeated headers.
- PDF password handling, with explicit missing/incorrect-password errors.
- Exact integer paise, Indian/western group separators, signed balances,
  day-first dates, debit/credit distinction and source row/page provenance.
- Explicit row issues for malformed, ambiguous or out-of-period rows.
- Synthetic chronological balance-chain check; no persistence or production
  reconciliation.
- Document limits: 10 MiB, 100 PDF pages, 100,000 rows.
- Rejects missing synthetic marker, unsupported tables, extra PDF body text,
  account token mismatch and unsupported formats. Unsupported real layouts,
  scanned PDFs/OCR, actual account verification, date/year rules and
  summary/footer handling require further verification.

## Run locally

From backend with the Python environment activated:

```powershell
python -m pip install -e ".[dev]"
python -m pytest -v tests/test_hdfc_preview.py
```

Fixtures are generated in memory by tests using Python CSV and ReportLab.
No real document, PDF password or transaction history should be committed.
The prototype is not reachable through FastAPI.

## How to prepare samples for verification

1. Open the downloaded statement on your own machine. Do not upload it.
2. Create a new CSV with the same encoding, delimiter, literal header spelling
   and placement, preamble, row format, blank fields, ordering and summary/footer
   structure. Replace every data field with invented dates, descriptions,
   references, account information and amounts. Preserve relationships such
   as running balances and include at least one debit and credit.
3. Create a new PDF (e.g. using a word processor or spreadsheet export).
   Reproduce the actual column positions, wrapping, metadata label placement,
   repeated page headings, summary, footer, and multi-page layout with
   fictional information. Do not redact the original PDF and upload it:
   hidden text, annotations, embedded files and metadata may survive redaction.
   Avoid copying a bank logo or signing/sealing a fictional statement.
4. Indicate whether the original PDF is password-protected, whether its
   text is selectable, and its export channel (app or net banking).
   If providing an encrypted synthetic PDF, use a new disposable test password,
   never the original password.
5. Check the new files' visible text, properties and PDF text layer for any
   original details. Keep samples outside Git and share only the fictional
   copies or plain-text schema. Real data is not allowed in this repository.

For CSV a simple typical-looking example (fictional, not a verified export):

```csv
Date,Narration,Chq./Ref.No.,Value Dt,Withdrawal Amt.,Deposit Amt.,Closing Balance
01/01/26,Synthetic purchase,000001,01/01/26,150.00,,850.00
03/01/26,Synthetic receipt,000002,03/01/26,,500.00,1350.00
```

Add your export's actual metadata labels and footer shape using dummy values.
The example starts at a fictional opening balance of INR 1,000.00.
Do not change your actual column names to match this example.

## Remaining acceptance criteria

Compare both samples with the candidate layout, specify supported variants,
implement real layout metadata and account verification, add fixture tests for
row detection, wrapping, separators, ordering, summaries and unsupported layouts,
and review coverage before registering the adapter. DEV-08/09 will handle
upload orchestration, persistence and confirmation.
