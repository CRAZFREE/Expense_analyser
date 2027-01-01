# API v1 contract — frontend/backend coordination draft

Status: proposed interface for review; only GET /api/v1/health is implemented today. Mock examples in [examples](examples/) are synthetic and may be used by frontend development. Do not expose the local server beyond loopback.

## Conventions

- Base path: /api/v1. JSON except multipart upload.
- IDs: opaque UUID strings. Banks: HDFC, SBI, PNB, CANARA.
- Dates: YYYY-MM-DD, with inclusive from/to filters; ISO 8601 UTC timestamps for events.
- INR amounts: integer paise, never rupees or binary floating-point amounts. Positive debit/credit amount with direction; balances and net metrics may be signed. JSON amounts must be safe JS integers; reject overflow at API boundary.
- Nullable values mean unknown/not available, not zero. Frontend converts paise to rupees for display.
- Paginated lists: page (1-based), page_size (1–100), total, items; default sort newest transaction date then stable ID descending.
- Unknown/error states must be represented explicitly. Never include raw upload contents/passwords or private identifiers in error messages or logs.

## Endpoint plan

| Method | Path | Request / result |
| --- | --- | --- |
| GET | /health | {status: "ok"} (implemented) |
| GET | /accounts | List {items: [{id, bank, masked_account_number, label}]} |
| POST | /accounts | Register account {bank, label, masked_account_number}; returns account |
| POST | /statements/upload | multipart file, account_id, optional password; 202 with {id, status} |
| GET | /statements | Paginated import list with statement status records |
| GET | /statements/{id} | Import status and safe row issue summaries |
| POST | /statements/{id}/confirm | Commit a reconciled reviewed import; revision required; atomic and idempotent |
| GET | /transactions | Accepted transactions; filter from, to, account_id, category_id, review_status, direction, q |
| PATCH | /transactions/{id} | Correct financial type/category; revision required; returns updated record |
| GET | /analytics/summary | Consolidated summary; filters from, to, account_id |
| GET | /analytics/categories | {currency, from, to, items: [{category_id, category_name, net_expense_paise, transaction_count}]} |
| GET | /analytics/trends | {currency, from, to, granularity, items: [{period_start, period_end, income_paise, net_expense_paise, net_cash_flow_paise}]} |

Import lifecycle: queued -> processing -> needs_review or ready -> committed. failed is terminal for that import attempt. A staged import is excluded from dashboard metrics until committed. Wrong-password/unsupported-format responses are explicit. Repeated import must not duplicate transaction records. Confirmation for imports with unresolved reconciliation errors must fail.

## Statement status
See [synthetic import status](examples/statement-status.json) and [accounts](examples/accounts.json). Fields: id, account_id, status, revision, detected_rows (nullable until processed), extracted_rows, rejected_rows, reconciliation_status (pending/pass/fail/unavailable), issues (safe row number/code/message). If no reliable balances are available, require explicit review rather than assuming reconciliation passed. No statement password in responses.

## Transaction record

See [synthetic transaction page](examples/transactions.json). Fields: id, account_id, transaction_date, value_date (nullable), description, direction, amount_paise, balance_paise (nullable), transaction_type, category (nullable object with id and name), review_status, revision.

transaction_type: income, expense, internal_transfer, investment, refund, loan_disbursement, loan_principal, withdrawal, card_settlement, unknown. review_status: pending, reviewed. A bank debit does not automatically mean consumption expense.

PATCH corrections accept transaction_type and/or category_id plus revision; conflict returns 409; account, source, amounts and dates are immutable in this endpoint. Corrections to extraction require a separate audited workflow.

## Summary metrics

See [synthetic summary](examples/summary.json), [category breakdown](examples/categories.json) and [monthly trends](examples/trends.json).
- Income: classified income only.
- Net expense: classified expenses less linked refunds. Refund-only periods can be negative.
- Net savings: income minus net expense; not account balance.
- Savings rate: 100 * net savings / income, or null when income is zero.
- Cash flow: total committed credit minus debit for selected accounts, including transfers to/from accounts outside the selection; not equivalent to consumption savings.
- Unresolved amounts: count and absolute gross amount of unknown/pending-purpose transactions. Do not represent unresolved transactions as confirmed expenses.
- Coverage: partial if unresolved items or known incomplete import coverage; otherwise observed, not proof all user's bank activity is present. Before any committed transactions, UI shows empty state.
- Category breakdown: net expense per category, with uncategorized expense as a separate bucket. Negative amounts are displayed separately rather than drawn as donut slices.
- Trends: one bucket per day/month (including zero buckets); same semantics as summary.

## Error envelope (planned)
HTTP 400 invalid file/unsupported input, 404 unknown resource, 409 revision/concurrency conflict, 413 file too large, 422 validation, 500 unexpected failure. JSON body: {error: {code, message, field_errors: [{field,message}]}}. Framework default validation errors remain possible until a unified error handler is implemented.

## Coordination
Frontend mocks may implement the shapes now. Backend owner will implement and validate actual routes later; any breaking change is agreed with frontend owner and documented here first. For real personal data, privacy/security checks are required before use.
