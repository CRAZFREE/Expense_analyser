# Contribution guide

## Branches

| Branch | Purpose |
| --- | --- |
| `main` | Stable releases only |
| `develop` | Integrated and tested development |
| `feature/<issue>-<topic>` | New functionality from develop |
| `fix/<issue>-<topic>` | Bug fix from develop |

Never force-push shared branches. Do not commit directly to main or develop after the initial setup. Branch protection must be enabled in repository settings to enforce this policy.

## Development workflow

1. Select an open issue and agree ownership before starting.
2. Update your local develop branch: `git switch develop`, then `git pull --ff-only origin develop`.
3. Create a feature branch: `git switch -c feature/12-parser-contract` (replace 12 and the topic).
4. Keep each change focused. Use clear commit messages such as `feat: add statement parser contract` or `test: cover reconciliation edge cases`.
5. Run backend tests and frontend build as applicable. Document any tests you could not run.
6. Push your feature branch and open a PR into develop. Reference the issue number, explain scope and include test results.
7. Request review from the other contributor. Resolve comments and wait for CI checks before merging. Prefer squash merging feature branches.
8. Close the issue after the change is integrated. For release, open a develop-to-main pull request; use a merge commit to preserve shared-branch history.

## Definition of done

- Issue acceptance criteria met; tests cover happy paths and failure cases.
- No silent transaction loss or unreviewed ambiguous duplicate removal.
- Financial amounts use exact integer paise.
- Documentation updated as needed.
- No secrets, personal bank statements, account identifiers, real transaction records or financial exports in Git, issues, PRs or CI. Use synthetic fixtures only.

## Branch protection recommendation

Protect main and develop with one approving review, required backend/frontend CI checks after they appear, and disallow force pushes and branch deletion. In a two-person team, agree a reviewer before opening PRs. Administrative changes and collaborator permissions are managed in GitHub settings, not enforced by this document.
