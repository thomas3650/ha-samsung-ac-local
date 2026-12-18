# Plan: DTLS Session Recovery and Unavailable State on Poll Failure

- **Issue:** [#24](https://github.com/thomas3650/ha-samsung-ac-local/issues/24)
- **Spec:** [`docs/superpowers/specs/2026-12-18-session-recovery.md`](../specs/2026-12-18-session-recovery.md)
- **Branch:** `fix/session-recovery`

## Tasks

### Task 1: Timeout-triggered reconnect and total-failure detection in `api.py` (and `__init__.py`)
- **Review:** yes
- **Tests first (`tests/test_api.py`):**
  - Single timeout does not disconnect or reconnect (`_consecutive_timeouts == 1`).
  - Second consecutive timeout (`_timeout_reconnect_threshold == 2`) disconnects the stale session, reconnects (re-running `_connect_locked`), and succeeds when the retry gets a response.
  - A valid response resets `_consecutive_timeouts` to `0`.
  - `_get()` lets `SamsungACConnectionError` propagate instead of returning `None`.
  - `set_hvac_mode()` catches `SamsungACConnectionError` on its `4.00` fallback `self._get(Resource.MODE)` and returns `False`.
  - `get_status()` aborts immediately when `_get()` raises `SamsungACConnectionError` (does not keep polling remaining endpoints).
  - `get_status()` disconnects and raises `SamsungACRequestError` when zero CoAP responses are received across the poll cycle.
  - `get_status()` re-polls `power/vs/0` once if `status.power is None` after a mid-poll recovery (so `climate.py` receives the actual power state).
- **Implementation (`custom_components/samsung_ac_local/api.py`, `custom_components/samsung_ac_local/__init__.py`):**
  - Add `_timeout_reconnect_threshold = 2`, `_consecutive_timeouts = 0`, and `_response_count = 0` on `SamsungACClient`.
  - Reset `_consecutive_timeouts = 0` in `_connect_locked()`, `_disconnect_locked()`, and on any valid CoAP response in `_request_locked()`.
  - Increment `_response_count` on any valid CoAP response in `_request_locked()`.
  - In `_request_locked()`, on `SamsungACRequestError`: increment `_consecutive_timeouts`; if `attempt == 0` and `_consecutive_timeouts >= _timeout_reconnect_threshold`, log a warning, call `_disconnect_locked()`, and retry on attempt `1`.
  - In `_get()`, catch only `SamsungACRequestError` (let `SamsungACConnectionError` propagate).
  - In `set_hvac_mode()`, catch `SamsungACConnectionError` around the `4.00` fallback `_get(Resource.MODE)` and return `False`.
  - In `get_status()`, snapshot `_response_count` under `self._lock`; after polling, if `status.power is None` and responses arrived, re-poll `_poll_power(status)`; if zero responses arrived, call `self.disconnect()` and raise `SamsungACRequestError`.
  - In `__init__.py`, include `client.get_device_info()` inside the `try ... except SamsungACConnectionError` block in `async_setup_entry()`.

### Task 2: Exponential poll backoff and unavailable state in `coordinator.py`
- **Review:** yes
- **Tests first (`tests/test_coordinator.py`, `tests/test_entities.py`):**
  - Consecutive `SamsungACConnectionError` / `SamsungACRequestError` failures in `SamsungACCoordinator._async_update_data()` raise `UpdateFailed` and back off `update_interval` (`30s -> 60s -> 120s -> 240s -> 300s` cap).
  - A custom `poll_interval` larger than `MAX_BACKOFF_INTERVAL` is never shortened.
  - A successful poll resets `_consecutive_failures` to `0` and restores `update_interval` to the configured `poll_interval`.
  - When coordinator update fails (`last_update_success == False`), `SamsungACClimateEntity.available` is `False` (unavailable in Home Assistant).
- **Implementation (`custom_components/samsung_ac_local/coordinator.py`):**
  - Add `MAX_BACKOFF_INTERVAL = 300`.
  - Track `_base_poll_interval` and `_consecutive_failures`.
  - Adjust `self.update_interval` on failure (exponential backoff capped at `max(_base_poll_interval, 300s)`) and restore `_base_poll_interval` on success.

### Task 3: Update documentation
- **Review:** no
- **Changes (`docs/requirements.md`, `docs/decisions.md`):**
  - Add `R6` and `R7` to `docs/requirements.md`.
  - Add `D4` to `docs/decisions.md` explaining the 2-timeout reconnect threshold, failing fast on `SamsungACConnectionError` / zero-response polls, and coordinator-level poll backoff.
- **Verification:** Run `scripts/check` (ruff check, ruff format, pytest, `scripts/check_links.py`).
