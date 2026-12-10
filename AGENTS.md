# ha-samsung-ac-local

Home Assistant custom integration for local control of Samsung OCF air conditioners and heat pumps over DTLS/CoAP (fork of `karelkryda/ha-samsung-ac-local`).

## Commands

- Run all checks: `scripts/check`
- Tests only: `.venv/bin/pytest tests/`
- Lint/format: `.venv/bin/ruff check custom_components tests && .venv/bin/ruff format --check custom_components tests`

## Hard rules

1. Never commit on or push directly to `main`; work in a branch/worktree and merge via pull request.
2. No secrets or personal data (IPs, MACs, account IDs, names) in git, tests, docs, or issues.
3. Never bypass a hook (`--no-verify`, `-n`, `SKIP=`).
4. Pin GitHub Actions to full commit SHAs with least permissions, `persist-credentials: false`, and `timeout-minutes`.
5. Write code, comments, docs, commits, and PR titles in English (Conventional Commits: `feat|fix|docs|test|chore|refactor|ci`).
6. One source per fact; update docs in the same PR as the code they describe.
7. Auto-memory is off; write lasting notes to `docs/notes.md`.
8. Never read `.env`, `.env.*`, `local/`, or `captures/`.
9. Validate outside input at the edge; never pass it into a shell, SQL, or code.

## Includes

- @[Way of working](docs/way-of-working.md)
- @[Documentation map](docs/README.md)
- @[Security](docs/security.md)
- @[Notes](docs/notes.md)
