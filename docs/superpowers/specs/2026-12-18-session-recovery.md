# Spec: DTLS Session Recovery and Unavailable State on Poll Failure

- **Issue:** [#24](https://github.com/thomas3650/ha-samsung-ac-local/issues/24)
- **Date:** 2026-12-18
- **Requirements:** R1, R6, R7 (R6 and R7 to be added to `docs/requirements.md`)

## Problem

1. **Stale DTLS session is never torn down on timeouts.**
   `_receive_response()` raises `SamsungACRequestError("No response within 6s")` on timeout. `_request_locked()` re-raises `SamsungACRequestError` without closing or re-establishing the DTLS session, and `_get()` catches it and returns `None`. Because DTLS runs over UDP, a dropped session, unit reboot, or DTLS port shift produces silent timeouts rather than `SSL.Error`/`OSError`, leaving polling stuck timing out on every endpoint (~90s per cycle) indefinitely.
2. **Total poll failure leaves entities available with misleading state.**
   Because `_get()` swallows all connection and request errors, `get_status()` returns an empty `ACStatus()` instead of raising. `SamsungACCoordinator._async_update_data()` never raises `UpdateFailed`, so `CoordinatorEntity.available` remains `True`: sensors become `unknown` while `SamsungACClimateEntity` falls back to `hvac_modes = ["off"]` and reports `off` instead of `unavailable`.

## New requirements (`docs/requirements.md`)

- **R6:** Recover automatically from a stale DTLS session on consecutive request timeouts by tearing down the session and reconnecting (including `/oic/res` DTLS port re-discovery when auto-discovery is enabled), with exponential backoff on repeated poll failures until communication resumes.
- **R7:** Mark all entities `unavailable` when a status poll receives no responses from the unit, rather than returning an empty `ACStatus` that reports sensors as `unknown` and the climate entity as `off`.

## Design

### 1. Timeout-triggered reconnect in `api.py` (`SamsungACClient`)

- Add class attribute `_timeout_reconnect_threshold: int = 2` alongside `_timeout`, `_recv_timeout`, and `_max_retries`.
- Track two integer counters on `SamsungACClient` (guarded by `self._lock`):
  - `_consecutive_timeouts: int = 0` — reset to `0` in `_connect_locked()`, `_disconnect_locked()`, and whenever `_request_locked()` receives a valid CoAP response.
  - `_response_count: int = 0` — incremented whenever `_request_locked()` receives a valid CoAP response (any CoAP code, including `2.xx` and `4.04`).
- In `_request_locked()`:
  - When `_receive_response()` raises `SamsungACRequestError`:
    - Increment `_consecutive_timeouts`.
    - If `attempt == 0` and `_consecutive_timeouts >= _timeout_reconnect_threshold`:
      - Log a warning that consecutive timeouts triggered a reconnect.
      - Call `_disconnect_locked()` (tears down the stale session and resets `_consecutive_timeouts = 0`).
      - `continue` to attempt `1`, which runs `_ensure_connected()` -> `_connect_locked()` (including `/oic/res` port re-discovery when `port` is unset) and retries the request once.
    - Otherwise re-raise `SamsungACRequestError`.
  - When `_receive_response()` returns a valid CoAP response:
    - Reset `_consecutive_timeouts = 0` and increment `_response_count += 1`.
- Why threshold `2` instead of `1`: tolerates an isolated single-packet timeout on a healthy session without forcing a 4–5s DTLS handshake, while still recovering within 12s + handshake on a dead session (well within the default 30s poll interval).

### 2. Fail fast and raise on total poll failure in `api.py`

- In `_get()`:
  - Catch only `SamsungACRequestError` (log warning and return `None`).
  - Let `SamsungACConnectionError` propagate so a failed reconnect/handshake aborts the current poll immediately instead of retrying the handshake on all remaining endpoints.
- In `set_hvac_mode()`:
  - Catch `SamsungACConnectionError` on the `4.00` fallback `self._get(Resource.MODE)` and return `False`, keeping the `bool` contract of setters.
- In `get_status()`:
  - Snapshot `responses_before` from `_response_count` (under `self._lock`) before polling.
  - Run the `_poll_*` calls. Any `SamsungACConnectionError` propagates immediately.
  - If `status.power is None` and `_response_count > responses_before` (the session recovered mid-poll after `_poll_power` timed out), re-poll `_poll_power(status)` once so `climate.py` does not misinterpret a missing `power` field alongside a valid `hvac_mode`.
  - If `_response_count == responses_before` at the end of the poll (zero CoAP responses received, e.g. DTLS handshake succeeded but CoAP server is unresponsive), call `self.disconnect()` and raise `SamsungACRequestError("No responses received from AC during status poll")`.
- In `__init__.py` (`async_setup_entry`):
  - Wrap `client.get_device_info()` in the same `except SamsungACConnectionError` handler as `client.connect()` so setup cleanly disconnects and raises `ConfigEntryNotReady`.

### 3. Exponential poll backoff in `coordinator.py` (`SamsungACCoordinator`)

- Add constant `MAX_BACKOFF_INTERVAL = 300` (5 minutes).
- Store `_base_poll_interval = timedelta(seconds=poll_interval)` and `_consecutive_failures = 0`.
- In `_async_update_data()`:
  - On success: if `_consecutive_failures > 0`, reset `_consecutive_failures = 0` and restore `self.update_interval = self._base_poll_interval`.
  - On `(SamsungACConnectionError, SamsungACRequestError)`:
    - Increment `_consecutive_failures += 1`.
    - Set `cap = max(self._base_poll_interval, timedelta(seconds=MAX_BACKOFF_INTERVAL))`.
    - Set `self.update_interval = min(self._base_poll_interval * (2 ** self._consecutive_failures), cap)`.
    - Raise `UpdateFailed(msg) from err`.
- With default `poll_interval = 30s`, failed polls back off `60s -> 120s -> 240s -> 300s` and immediately return to `30s` on recovery.
- Because `DataUpdateCoordinator` marks `last_update_success = False` on `UpdateFailed`, all `CoordinatorEntity` entities (climate, sensor, binary_sensor, switch, button) automatically become `unavailable` in Home Assistant.

## Out of scope

- No changes to `climate.py`, `sensor.py`, `binary_sensor.py`, `switch.py`, or `button.py` (standard `CoordinatorEntity.available` already tracks `coordinator.last_update_success`).
- No active keepalive packets or background threads; recovery happens synchronously during normal polling or commands.

## Documentation updates

- Add `R6` and `R7` to `docs/requirements.md`.
- Add `D4` to `docs/decisions.md` recording the 2-timeout reconnect threshold and coordinator-level poll backoff.
