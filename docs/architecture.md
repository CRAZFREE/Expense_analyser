# Architecture baseline

## Principles
- Local-first modular monolith, with a clear API boundary.
- Financial processing must be deterministic and auditable.
- Store money as integer paise; do not use floating-point rupees.
- Preserve source-row provenance; do not silently drop ambiguous rows.
- No external AI or banking integration in the first release.

## Modules

Browser (React + TypeScript) -> FastAPI -> service layer -> parser / processing / intelligence / analytics -> repository layer -> SQLite.

Bank adapters implement one common parser contract. Each format must be verified against synthetic or appropriately anonymized samples before enabling it. SQLite and SQLAlchemy with Alembic provide the initial schema; PostgreSQL is a future deployment option. User corrections must override machine guesses.

## Import lifecycle
1. Validate file type, size and account selection.
2. Fingerprint the file; identify the bank and parser.
3. Extract, normalize and reconcile transactions.
4. Review ambiguous rows, overlapping statements and internal transfers.
5. Persist accepted data atomically with provenance.
6. Compute metrics from accepted records.

## Data model
DEV-03 implements local owner partitions, bank accounts, statements, transactions, and statement-to-transaction mappings with scoped foreign keys. Categories, merchants, classification history and transfer links remain planned. See [persistence](persistence.md).

## Financial semantics
Distinguish spending from transfers, investments, cash withdrawals, debt principal and settlements. Refunds offset related spending. Unresolved transactions remain in a review queue. Ratios with zero denominators are unavailable.

## Implementation status
The API health endpoint, frontend connectivity screen, canonical parser contract, and initial persistence schema are implemented. Bank adapters, import orchestration, financial processing and analytics remain future work.
