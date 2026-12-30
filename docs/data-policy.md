# Development data policy

- Never commit real statements, screenshots, receipts, transaction descriptions, bank account numbers, balances, database files, exports, API credentials or PDF passwords.
- Keep real data outside Git, preferably in an encrypted local directory. The .gitignore is a safeguard, not a security boundary.
- Use synthetic data generated for testing. Do not simply mask an account number while retaining identifiable transaction history.
- Inspect `git status` and staged diffs before committing. Do not force-add ignored files.
- No financial details in issues, pull requests, CI artifacts or logs.
- The service binds to loopback by default. Do not expose it to a network until authentication and security controls are implemented.
- The foundation has no encrypted database, authentication or upload functionality. These must be implemented and validated before use with personal financial data.
