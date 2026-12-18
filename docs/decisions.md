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

## D3: Create entities only for what the unit reports

- **Date:** 2026-12-10
- **Decision:** Sensors, binary sensors, switches and buttons are added once the coordinator has a non-`None` value for their `ACStatus` field (buttons name the field that shows support, such as `freeze_wash_active`). A listener on the coordinator adds the rest when a value first arrives. An entity already in the entity registry is always created, because some fields may appear only while their feature runs. The climate entity is always created.
- **Why:** Units differ in which resources and options they serve. On a heat pump that answers `4.04` or omits fields, a third of the entities stayed `unknown` for good. Waiting for the first value, instead of deciding once at setup, keeps an entity whose first read timed out.
- **Not done:** The integration does not delete registry entries left by earlier versions, so those entities keep appearing until the user deletes them once; after that they come back only if the unit reports a value.

## D4: Reconnect DTLS after consecutive timeouts and back off failed polls in the coordinator

- **Date:** 2026-12-18
- **Decision:** Tear down and re-establish the DTLS session after `2` consecutive CoAP request timeouts inside `SamsungACClient._request_locked()`, propagate `SamsungACConnectionError` out of `_get()` so polls fail fast, raise `SamsungACRequestError` from `get_status()` when zero CoAP responses arrive, and apply exponential poll backoff (capped at `300s`) in `SamsungACCoordinator` until a poll succeeds.
- **Why:** DTLS runs over UDP, so a dropped session, unit reboot, or DTLS port shift produces silent request timeouts rather than `SSL.Error`/`OSError`. A threshold of `2` tolerates an isolated dropped datagram without paying a 4–5s handshake while still recovering within a single 30s poll cycle. Raising on total poll failure lets `DataUpdateCoordinator` mark all entities `unavailable` instead of leaving sensors `unknown` and the climate entity `off`, and keeping backoff in the coordinator avoids sleeping inside blocking executor threads.
