# Decisions

Lasting technical decisions for this fork. Entries are not edited except to mark them superseded.

## D1: Maintain as a standalone AGPLv3 derivative of `karelkryda/ha-samsung-ac-local`

- **Date:** 2026-12-10
- **Decision:** Maintain this repository as a standalone public AGPLv3 derivative of `karelkryda/ha-samsung-ac-local` (preserving upstream git history, license, and attribution) while keeping its `custom_components/samsung_ac_local/` layout, `requirements.txt`, and `.ruff.toml`.
- **Why:** HACS requires `custom_components/<domain>/` at the repository root, and keeping upstream's packaging layout avoids gratuitous churn while standalone ownership enables our own issue tracker, Actions, and `release-please` without GitHub fork-UI coupling.
- **Differs from the hub:** P-CI-13 (as of hub practice dated 2026-11-20) — keeps upstream `custom_components/` + `requirements.txt` + `.ruff.toml` instead of `src/` + `uv_build` + `mypy`.
- **Differs from the hub:** P-SEC-7 (as of hub practice dated 2026-11-20) — no `uv.lock` while tracking upstream `requirements.txt` (Dependabot alerts cover `requirements.txt`).

## D2: Automatic DTLS port discovery via plain CoAP `/oic/res`

- **Date:** 2026-12-10
- **Decision:** Discover the DTLS port on connect and reconnect by querying plain CoAP `GET /oic/res` (with a 1-byte token) on UDP `49154` first, falling back to a small ephemeral scan (`49152–49165`) and finally default `49154`, with an optional manual DTLS port override in setup and options.
- **Why:** Some Samsung OCF units serve plain CoAP on `49154` and DTLS on another ephemeral port that can shift across reboots, while ignoring OCF multicast and port `5683`.
