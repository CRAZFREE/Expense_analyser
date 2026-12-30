# MVP roadmap

| Milestone | Acceptance criteria |
| --- | --- |
| M1: Foundation | Launchable API and frontend; automated smoke tests; data protection conventions |
| M2: Parser contract | Typed records, explicit parsing failures, synthetic fixtures |
| M3: Bank adapters | HDFC, SBI, PNB, Canara; verified date, debit, credit and balance extraction |
| M4: Processing | Exact paise conversion, reconciliation, provenance, conservative deduplication and internal-transfer review |
| M5: Persistence | SQLite schema, migrations, atomic imports and account isolation |
| M6: Classification | Merchant rules, review queue, user correction history; ML only after suitable labels exist |
| M7: Dashboard | Accurate KPIs, period filters, expense breakdown, cash-flow trends and transaction list |
| M8: Validation | Import-to-dashboard integration tests, sensitive-data review, backup and deletion strategy |

Budget tracking, recurring payments, forecasting and commercial multi-user deployment follow the MVP.

## Release rule
No real financial data should enter the repository. Do not ship a parser with unverified format support or silently omit failed rows.
