# DEV-03 — Local persistence

DEV-03 provides an explicit SQLite schema and a first Alembic migration. No upload,
classification, reconciliation, deduplication or analytics endpoints are enabled.

## Tables

| Table | Purpose |
| --- | --- |
| owners | Opaque local ownership partition, not an authenticated user |
| accounts | Internal account UUID, owner, bank, label, optional masked identifier |
| statements | Account/bank, SHA-256 fingerprint, format, period, optional balances, parser version, lifecycle/reconciliation state and revision |
| transactions | Canonical date, narration, reference, direction, integer paise, optional balance, classification/review state and revision |
| source_mappings | Statement row/page provenance linked to a canonical transaction |

Composite foreign keys ensure an account, statement and source mapping cannot cross
owner/account boundaries. One statement row cannot map to multiple transactions.
Multiple statement rows may refer to the same canonical transaction after future
deduplication. Date/amount matches are not unique keys. Hashes are indexed, not
unique: retry and overlap policy belongs to DEV-08/09.

Use owner-scoped repository reads and trusted owner IDs supplied by the future
service layer. Database constraints do not replace authorization. The API must not
expose financial data until access controls and privacy checks are implemented.

## Local development (synthetic data only)

From the backend directory, using an activated Python 3.12+ environment:

```powershell
python -m pip install -e ".[dev]"
python -m alembic upgrade head
python -m alembic current
python -m pytest -v
```

The default database is `~/.expense-analyser/expenses.sqlite3` (outside the repository).
Optionally set `EXPENSE_DB_PATH` to a local absolute path outside Git. Do not place
it in shared/synced folders. On Windows, the default is under the user's home directory.
The application does not run migrations or create a database automatically on launch.

To validate rollback, point EXPENSE_DB_PATH at a **disposable synthetic database**
before running `python -m alembic downgrade base`. Downgrade drops the ledger tables
and deletes their data. Upgrade again with `python -m alembic upgrade head`.
Never run destructive migrations against a database containing real data without a
validated backup/restore process.

New schema changes require a new migration, not edits to a deployed revision.
Use `python -m alembic revision --autogenerate -m "description"`, inspect generated
operations and write upgrade/downgrade tests.

## Constraints and limits

- All monetary values are exact integer paise in the JavaScript safe-integer range.
  ORM validation rejects floats and booleans; SQLite CHECK constraints reject
  fractional stored values, out-of-range values and nonpositive amounts. SQLite
  integer affinity can coerce integral inputs; validate at the parser/service boundary.
- Foreign keys are enabled on each connection. Use a single explicit session
  transaction for atomic work (e.g. `with session_factory(engine).begin() as session:`).
- This schema cannot prove import completeness, enforce lifecycle transitions, or
  guarantee a transaction has a source mapping. DEV-08/09 must enforce these
  invariants when confirming imports and expose only committed, validated records.
- Row issue storage, categories, audited corrections, revision conflict handling,
  transfer matching, and idempotent confirmation are future service/schema changes.
- No encrypted database or authentication is included. No raw statement bytes
  or passwords are stored. The database is for synthetic development only.
