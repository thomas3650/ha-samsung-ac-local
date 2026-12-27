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

## D5: Retransmit CoAP CON requests, retain partial-poll values, and tolerate one failed poll

- **Date:** 2026-12-20
- **Decision:** Retransmit confirmable CoAP (`CON`) requests with the same Message ID and token (`_recv_timeout = 2.0s`, `_max_retries = 3`, preserving the 6s timeout ceiling and stopping retransmission once a matching empty ACK arrives); retain last known `ACStatus` fields only for resources that timed out during an otherwise successful partial poll in `SamsungACClient.get_status(previous=...)`; tolerate one consecutive failed poll (`UNAVAILABLE_FAILURE_THRESHOLD = 2`) in `SamsungACCoordinator` once initial data exists before raising `UpdateFailed` and backing off; and downgrade transient polling `GET` timeouts and automatic timeout-triggered reconnect notices from `WARNING` to `DEBUG`.
- **Why:** Over lossy or higher-latency UDP links (Wi-Fi, VPN, or cellular), isolated dropped datagrams and brief (<60s) connectivity blips are normal. Retransmitting the same `CON` datagram per RFC 7252 lets single dropped packets recover in ~2s instead of stalling for 6s; resource-scoped fallback prevents single-endpoint timeouts from blinking sensors to `unknown` (and triggering `utility_meter` warnings) without freezing legitimately cleared fields; a one-poll grace period avoids `unavailable` flaps during brief drops while still surfacing sustained outages and initial setup failures; and `DEBUG` logging for self-healing poll events keeps Home Assistant logs quiet while preserving `WARNING`/`ERROR` on explicit `POST` command failures and sustained outages.

## D6: Require Home Assistant 2026.11 and test on the newest release

- **Date:** 2026-12-27
- **Decision:** The climate entity uses only the `_attr_native_*` temperature attributes, so `hacs.json` requires Home Assistant `2026.11.0`, the first release that has them. `requirements.txt` pins the newest Home Assistant, and the tests run on it.
- **Why:** Home Assistant drops the old attributes in 2027.11 and warns about them on every start. The owner runs the newest release, so supporting both sets would be code nobody here uses.
- **Cost:** The latest `pytest-homeassistant-custom-component` (`0.13.375`) targets Home Assistant 2026.10. Until a release supports 2026.11 or later, three things bridge the gap: the uv override in `pyproject.toml`, the plugin order in its `addopts`, and the shim and `pytest_plugins` in `tests/conftest.py`. Installing `requirements.txt` therefore needs uv; pip rejects the conflicting pins. Remove all three once the library catches up.
- **Also pinned:** `habluetooth`, at the version Home Assistant's `bluetooth` integration asks for. The test library patches its internals, and an unpinned install picks a newer release that breaks every test. Update it together with `homeassistant`.

## D7: Decode the outdoor temperature as the raw value minus 55

- **Date:** 2026-12-27
- **Decision:** The `OutdoorTemp` mode option is read as degrees Celsius plus 55, for every unit. This replaces upstream's reading of it as Fahrenheit.
- **Why:** Over two weeks at about −1 to 8 °C, the raw value minus 55 stayed within about 1 °C of a separate outdoor sensor, while the Fahrenheit reading was 9 to 14 °C too high. One raw step matches one degree Celsius. The two readings agree near 29 °C, which hides the error in summer.
- **Limits:** The offset comes from readings of one heat pump, not from Samsung documentation. No unit is known to send Fahrenheit, so there is no option to choose.
