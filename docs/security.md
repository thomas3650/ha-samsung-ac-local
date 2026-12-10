# Security

## Threat model

This is a public Home Assistant custom integration communicating over a local network with Samsung OCF air conditioners.

### Secrets

- None in this repository.
- `custom_components/samsung_ac_local/cert.py` holds Samsung's public global cloud OCF client certificate/key used to authenticate to paired devices on the LAN; it is not a personal credential and is allowlisted in `.gitleaks.toml` and `.pre-commit-config.yaml`.

### Outside boundaries

| Boundary | Input source | Validation |
|---|---|---|
| Config / options flow | User input (`host`, `port`, `poll_interval`) | Voluptuous schemas validate port `1–65535` and poll interval `5–300` |
| Plain CoAP `/oic/res` discovery | LAN UDP responses | Validates CoAP header/token, CBOR decoding, and port bounds `1–65535`; a block-wise reply is capped at `DISCOVERY_MAX_BLOCKS` blocks |
| DTLS/CoAP responses | LAN AC responses | Validates CoAP token match, CBOR decoding, and enum/numeric parsing; never passes payloads to shell/eval/SQL |

### What it never does

- Never connects to Samsung cloud servers or external endpoints.
- Never executes shell commands, `eval`/`exec`, or dynamic imports from device payloads.
- Never commits personal IPs, MACs, account IDs, or private credentials.

## What keeps it so

- `gitleaks` on every PR, push to `main`, and weekly history scan (`.github/workflows/gitleaks.yml`).
- `zizmor` offline in pre-commit and online weekly (`.github/workflows/weekly-security.yml`).
- `ruff` security rules (`S`) in pre-commit and full `ruff` + `pytest` + link checks in `scripts/check`.
- Private vulnerability reporting via [`SECURITY.md`](../SECURITY.md).
