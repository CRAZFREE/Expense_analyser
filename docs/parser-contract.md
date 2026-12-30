# DEV-02: Canonical statement extraction contract

## Scope

`backend/app/parsers/contracts.py` contains immutable, validated Pydantic extraction records. `base.py` defines the adapter interface. They do not import statements into a database, classify financial purpose, reconcile balances, or implement any bank's real file layout.

## Adapter responsibilities

1. Receive a validated StatementSource with bank, format, opaque internal account UUID, bytes and optional password. Upload size/signature checks and bank/account identification belong to the future orchestration layer.
2. Implement BaseStatementParser.extract; declare bank and supported_formats for verified layouts only.
3. Return StatementMetadata (period, account ID, optional balances), ParsedTransaction records and RowIssue records. Use chronological transaction dates as supplied by the bank; preserve source row order using row ordinals.
4. Enumerate every detected transaction row before interpreting it. SourceRow.row_number is a unique 1-based ordinal across the statement. Optional page_number gives PDF provenance. Each detected row must either yield a transaction or have an explicit row issue.
5. Return a ParseResult with parser version and expected_row_count. A complete extraction is not proof that every row was detected; the reconciliation and format-specific fixture tests must verify extraction coverage.
6. Raise StatementParseError with a typed code for document-level failures. Do not log raw descriptions, contents, statement passwords, bank identifiers, balances, or exception text that contains them.

## Field semantics

- Positive amount_paise plus direction (debit/credit); signed_amount_paise is computed, never stored separately. Reject floats, zero, negative amounts and bools. Zero-value rows, if observed, require a deliberate format-specific treatment rather than silent deletion.
- Balance is nullable and may be negative; no inferred debit/credit when unknown.
- Values use exact integer paise within JavaScript safe integer bounds (±9,007,199,254,740,991). Currency is INR.
- Account UUID is supplied by the application, not the actual account number. Parsing must verify that the statement corresponds to the selected account when such metadata is available.
- Date fields are Python date values, serialized as ISO YYYY-MM-DD.
- Source mapping is attached to a statement ID during future persistence. The raw description is preserved as text; avoid logging or exposing it outside the authorized local application.
- The parse contract does not mark internal transfers, refunds, expense categories, or duplicate transactions. Later modules determine these.

## Required follow-up
Implement real adapters with synthetic test fixtures and verified formats for HDFC, SBI, PNB and Canara independently. Never commit personal statements. Test opening/running/closing balance reconciliation and overlapping imports before admitting data to metrics.
