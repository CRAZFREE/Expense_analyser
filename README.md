# Expense Analyser

A local-first application for turning bank statements into useful expense and cash-flow analytics.

**Status:** repository foundation (pre-MVP). The parser contract and initial SQLite persistence schema are implemented; statement import, classification, and dashboard analytics are not implemented yet.

## Planned functionality
- Manual statement import: HDFC, SBI, PNB and Canara Bank (formats to be validated).
- Normalize transactions, reconcile balances and detect overlapping imports.
- Categorize transactions with rules and machine learning, including manual review.
- Consolidated income, expense, savings and cash-flow reports.

## Repository layout

- `backend/`: Python API and financial processing modules.
- `frontend/`: React + TypeScript application.
- `docs/`: architecture, development roadmap and data policy.
- `.github/`: automated checks and contribution workflow.

## Local development

Prerequisites: Python 3.12 and Node.js 22+ with npm.

Backend (PowerShell):

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

On Linux/macOS, replace the virtual environment Python path with `.venv/bin/python`.

In a separate terminal:

```sh
cd frontend
npm install
npm run dev
```

Open http://127.0.0.1:5173. API docs: http://127.0.0.1:8000/docs.

Backend checks: from `backend/`, run `python -m pytest` using the virtual environment. Frontend check: `npm run build` from `frontend/`.

## Persistence\n\nSee [DEV-03 persistence setup](docs/persistence.md) to initialize and test the local database. Use synthetic data only.\n\n## Privacy

Never commit real bank statements, transaction exports, databases, passwords, or financial identifiers. Use synthetic fixtures only. Read [the data policy](docs/data-policy.md). The API does not yet accept financial data; the local schema is for synthetic testing only.

## Development process

Use a `feature/<topic>` or `fix/<topic>` branch from `develop`. Open a pull request into `develop`; release tested changes through a `develop` → `main` pull request. See [CONTRIBUTING.md](CONTRIBUTING.md) for review and data safety conventions.
