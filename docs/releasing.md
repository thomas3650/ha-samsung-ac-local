# Releasing

## Workflows

| Workflow | Trigger | Purpose |
|---|---|---|
| `check.yml` | PR, push to `main` | Runs `scripts/check` (`ruff check`, `ruff format --check`, `pytest`, `check_links.py`) |
| `validate.yml` | PR, push to `main`, weekly Friday | Runs Hassfest and HACS validation |
| `pre-commit.yml` | PR, push to `main` | Runs `.pre-commit-config.yaml` hooks (actionlint, zizmor, ruff `S`, file checks) |
| `gitleaks.yml` | PR, push to `main`, weekly Monday | Secret scanning |
| `pr-title.yml` | PR events | Enforces conventional PR titles (`feat`, `fix`, `docs`, `test`, `chore`, `refactor`, `ci`) |
| `weekly-security.yml` | Weekly Monday | Online `zizmor` check on GitHub Actions |
| `release-please.yml` | Push to `main` | Opens/updates the release PR (bumping `manifest.json` and `CHANGELOG.md`), then tags and creates the GitHub Release when merged |

## Cutting a release

1. Merge conventional-titled PRs (`feat:`, `fix:`, etc.) to `main` via squash merge.
2. `release-please` opens or updates a release PR that bumps `custom_components/samsung_ac_local/manifest.json` and `CHANGELOG.md`.
3. Close and reopen the release PR if needed so CI runs on it, then merge it to cut the tag and GitHub Release for HACS.
