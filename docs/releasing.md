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

## Cutting a release

1. Update `version` in `custom_components/samsung_ac_local/manifest.json` in a PR.
2. Merge via squash merge to `main`.
3. Tag `vX.Y.Z` on `main` and publish a GitHub Release so HACS picks up the stable version.
