# Spec: Lossy-Link Resilience, Value Retention, and Quieter Logs

- **Issue:** [#27](https://github.com/thomas3650/ha-samsung-ac-local/issues/27)
- **Date:** 2026-12-20
- **Requirements:** R2, R6, R7, R8, R9 (R8 and R9 to be added to `docs/requirements.md`)

## Problem

Over lossy or higher-latency UDP links (such as Wi-Fi, VPN, or cellular connections), isolated dropped datagrams and brief connectivity drops (<60s) still produce avoidable timeouts, transient `unknown` sensor blips, and noisy logs:

1. **No CoAP `CON` retransmission:** `_request_locked()` sends each confirmable CoAP request once and waits `6s` (`_recv_timeout=3.0` × `_max_retries=2`) without ever resending the datagram. Every single dropped UDP packet fails after 6s.
2. **Partial poll timeouts reset fields to `None`:** `get_status()` starts from a blank `ACStatus()`. When a single endpoint (e.g. `energy/consumption/vs/0`) times out during an otherwise healthy poll, that field becomes `None` for one poll cycle, causing sensors to flicker to `unknown` and downstream helpers such as `utility_meter` to log warnings.
3. **Immediate `unavailable` on a single failed poll:** A single failed poll (e.g. a brief connectivity drop or single handshake timeout) immediately raises `UpdateFailed`, logging an `ERROR` and flapping all entities to `unavailable` even when the next poll recovers.
4. **Noisy `WARNING` logs on transient recovery:** Individual `GET` timeouts (`api.py`) and automatic timeout-triggered reconnects log at `WARNING`, flooding Home Assistant logs during normal self-healing operation on lossy links.

## Approaches considered

1. **CoAP `CON` retransmission + resource-scoped fallback in `api.py` + coordinator grace period (Recommended)**
   - Retransmit the exact same confirmable CoAP datagram (same Message ID and token, RFC 7252) inside `_receive_response()` (`2.0s × 3 = 6.0s` total budget, stopping retransmission if an empty ACK matching the request MID arrives).
   - Track timed-out resources inside `SamsungACClient.get_status(previous=...)` and copy only those resources' fields from `previous` when the poll otherwise succeeded.
   - Tolerate 1 consecutive failed poll (`UNAVAILABLE_FAILURE_THRESHOLD = 2`) in `SamsungACCoordinator` when `self.data` already exists, returning `self.data` at `DEBUG` level before raising `UpdateFailed` on the 2nd consecutive failure (~60s at default 30s polling).
   - Downgrade transient polling `GET` timeouts and automatic reconnect messages from `WARNING` to `DEBUG`.
   - *Trade-offs:* Cleanly preserves the `api.py` / `coordinator.py` boundary; never freezes fields the AC legitimately cleared/omitted (such as `alarms` emptying or `sleep_timer_minutes` disappearing from `mode/vs/0`); keeps `TEMPERATURE_DESIRED` fallback and mid-poll `power` re-poll intact.
2. **Generic `None`-merge in `coordinator.py` without CoAP retransmission**
   - *Why rejected:* Cannot distinguish a timed-out `GET` from a field the AC legitimately omitted or cleared, and still stalls for 6s on every single dropped UDP packet.

## New requirements (`docs/requirements.md`)

- **R8:** Retransmit confirmable CoAP (`CON`) requests with the same Message ID and token on UDP receive timeout before declaring failure (stopping retransmission once an empty ACK for that Message ID arrives), preserving the 6s per-request timeout ceiling.
- **R9:** Retain last known field values for individual resources that time out during a partial poll, tolerate one consecutive failed poll (~30–60s at the default 30s interval) before marking entities `unavailable` once initial data exists, and log transient poll timeouts and automatic reconnects at `DEBUG` rather than `WARNING`.

## Design

### 1. CoAP `CON` retransmission in `api.py` (`SamsungACClient`)

- Change class defaults on `SamsungACClient`:
  - `_recv_timeout: float = 2.0` (matches RFC 7252 `ACK_TIMEOUT`)
  - `_max_retries: int = 3` (1 initial send + 2 retransmits = `6.0s` total worst-case budget, unchanged from `3.0s × 2`)
- Update `_receive_response(self, retry_msg: bytes | None = None) -> tuple[str, Any]` (optional parameter preserves direct-call test compatibility):
  - Compute `expected_mid = struct.pack("!H", self._mid)` and `expected_token = bytes([self._mid & 0xFF])`.
  - Compute overall `overall_deadline = time.monotonic() + self._recv_timeout * self._max_retries`.
  - Track `acked = False`.
  - Loop `for attempt in range(self._max_retries):`
    - When `attempt > 0`:
      - If `retry_msg is not None` and `not acked`:
        - Log at `DEBUG`: `"Retransmitting CoAP request (MID %d, attempt %d/%d)"`.
        - Call `self._active_conn.send(retry_msg)`.
    - Compute `attempt_deadline = min(time.monotonic() + self._recv_timeout, overall_deadline)` (or `overall_deadline` when `acked` is `True`).
    - Wait with `select.select([self._active_sock], [], [], remaining)` until `attempt_deadline`.
    - On empty ACK (`data[1] == 0`): if `data[2:4] == expected_mid`, set `acked = True`; continue waiting.
    - On matching token: return `self._parse_response(data)`.
    - If `select` times out (`not ready`): break inner wait to either retransmit on the next iteration or exit if `acked` (or last attempt).
  - If all attempts expire without a matching response, raise `SamsungACRequestError(f"No response within {self._recv_timeout * self._max_retries:.0f}s")`.
- Pass `msg` from `_request_locked()` into `self._receive_response(msg)`.

### 2. Resource-scoped partial-poll value retention in `api.py` and `coordinator.py`

- In `api.py`:
  - Add a module-level mapping `_RESOURCE_FIELDS: dict[Resource, tuple[str, ...]]` mapping each polled `Resource` to the `ACStatus` field names it populates (with list fields copied shallowly so `previous` and `status` never share mutable lists).
  - Track `self._failed_resources: set[Resource]` during a `get_status()` call (cleared at start of `get_status()`, added in `_get()` when `SamsungACRequestError` is caught, and discarded if a subsequent `_get()` for the same resource succeeds — e.g. the mid-poll `power` re-poll).
  - Update `get_status(self, previous: ACStatus | None = None) -> ACStatus`:
    - Poll into a fresh `status = ACStatus()` (keeping `_poll_temperatures()` fallback to `TEMPERATURE_DESIRED` and mid-poll `if status.power is None: self._poll_power(status)` working identically).
    - If `not got_response`: disconnect and raise `SamsungACRequestError` as before (total failure is never masked).
    - If `previous is not None` and `failed_resources`:
      - For each failed `Resource`, copy its fields from `previous` into `status` (with special care for temperature resources: only copy `target_temperature`/`temperature_step` from `previous` if `status.target_temperature is None`, and only copy `temperature_min`/`temperature_max` if still `None`).
- In `coordinator.py`:
  - Pass `self.data` to `self.client.get_status` via `hass.async_add_executor_job(self.client.get_status, self.data)`.

### 3. Coordinator grace period before `unavailable` in `coordinator.py`

- Add constant `UNAVAILABLE_FAILURE_THRESHOLD = 2`.
- In `SamsungACCoordinator._async_update_data()`:
  - On `(SamsungACConnectionError, SamsungACRequestError)`:
    - Increment `self._consecutive_failures += 1`.
    - If `self.data is not None` and `self._consecutive_failures < UNAVAILABLE_FAILURE_THRESHOLD`:
      - Log at `DEBUG`: `"Transient poll failure (%d/%d) for %s: %s; keeping previous state"`.
      - Keep `self.update_interval` at `self._base_poll_interval` (so the next poll retries promptly in 30s rather than backing off).
      - Return `self.data` (entities remain available with no blip).
    - Otherwise (`self.data is None` on initial setup, or `self._consecutive_failures >= UNAVAILABLE_FAILURE_THRESHOLD`):
      - Apply exponential backoff (`current * 2`, capped at `max(self._base_poll_interval, MAX_BACKOFF_INTERVAL)`) and raise `UpdateFailed(msg) from err`.
  - On success:
    - Reset `self._consecutive_failures = 0` and restore `self.update_interval = self._base_poll_interval` as before.

### 4. Quieter log levels in `api.py`

- Downgrade `LOGGER.warning("GET %s failed: %s", ...)` in `_get()` to `LOGGER.debug(...)`.
- Downgrade `LOGGER.warning("%d consecutive timeouts on %s; reconnecting to %s", ...)` in `_request_locked()` to `LOGGER.debug(...)`.
- Keep `LOGGER.error` / `LOGGER.warning` for explicit command (`POST`) failures in `_post_with_code()` and `set_hvac_mode()`.

## Out of scope

- No changes to entity platforms (`climate.py`, `sensor.py`, `binary_sensor.py`, `switch.py`, `button.py`).
- No new user-facing config flow options (sensible defaults handle both LAN and lossy remote links).
- No changes to `/oic/res` plain CoAP discovery.

## Documentation updates

- Add `R8` and `R9` to `docs/requirements.md`.
- Add `D5` to `docs/decisions.md`.
