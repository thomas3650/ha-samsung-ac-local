# Lossy-Link Resilience, Value Retention, and Quieter Logs Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Eliminate avoidable UDP timeouts, transient `unknown`/`unavailable` entity blips, and noisy `WARNING` logs on lossy or high-latency links while keeping sustained outage detection intact.

**Architecture:** Add RFC 7252 CoAP `CON` retransmission and resource-scoped partial-poll value retention in `SamsungACClient` (`api.py`), add a 1-poll grace period before raising `UpdateFailed` in `SamsungACCoordinator` (`coordinator.py`), and downgrade transient polling/reconnect log messages to `DEBUG`.

**Tech Stack:** Python 3.13+, pyOpenSSL DTLS, CoAP/CBOR (`cbor2`), Home Assistant `DataUpdateCoordinator`, `pytest`, `ruff`.

**Spec:** [`docs/superpowers/specs/2026-12-20-lossy-link-resilience.md`](../specs/2026-12-20-lossy-link-resilience.md)

- **Issue:** [#27](https://github.com/thomas3650/ha-samsung-ac-local/issues/27)
- **Branch:** `fix/lossy-link-resilience`

## Global Constraints

- `api.py` has no dependency on `homeassistant.*` and must remain testable as a standalone Python module.
- Total worst-case CoAP request timeout ceiling stays `6s` (`_recv_timeout = 2.0`, `_max_retries = 3`).
- Total poll failure (zero CoAP responses in a poll cycle) must still disconnect and raise `SamsungACRequestError`.
- Initial coordinator refresh (`self.data is None`) must still raise `UpdateFailed` on the first failure.
- No personal data (IPs, MACs, locations, account IDs) in code, tests, docs, or commits.
- All checks (`scripts/check`: `ruff check`, `ruff format --check`, `pytest`, `scripts/check_links.py`) must pass.

## Review Focus

- **Empty ACK for a different (stale) Message ID:** Must NOT set `acked = True` and suppress retransmission of the current request (pinned in Task 1).
- **Empty ACK for the current Message ID:** Must stop retransmitting the `CON` request while continuing to wait for the separate `CON` response (pinned in Task 1).
- **Legitimately cleared/omitted fields on a successful GET:** When `mode/vs/0` or `alarms` succeeds and returns `None`/`[]`, the new value must overwrite `previous` rather than staying stuck at the old value (pinned in Task 2).
- **Mutable list isolation:** Copying `supported_modes`, `supported_swing`, `supported_convenient`, or `alarms` from `previous` must shallow-copy lists so mutating one `ACStatus` never mutates the other (pinned in Task 2).
- **`TEMPERATURE_DESIRED` fallback with `previous` set:** When `TEMPERATURES` fails or is unsupported and `TEMPERATURE_DESIRED` succeeds, the fresh `target_temperature` must be used rather than `previous.target_temperature` (pinned in Task 2).

---

### Task 1: CoAP `CON` retransmission and quieter transient logs in `api.py`

- **Review:** yes

**Files:**
- Modify: `custom_components/samsung_ac_local/api.py:156-165, 898-1046`
- Test: `tests/test_api.py`

**Interfaces:**
- Consumes: `SamsungACClient._build_message`, `SamsungACClient._parse_response`, `SamsungACClient._ack_if_confirmable`
- Produces:
  - `SamsungACClient._recv_timeout: float = 2.0`
  - `SamsungACClient._max_retries: int = 3`
  - `SamsungACClient._receive_response(self, retry_msg: bytes | None = None) -> tuple[str, Any]`

- [ ] **Step 1: Write failing tests in `tests/test_api.py`**
  - `test_request_retransmits_same_con_message_on_timeout`: `select.select` returns `([], [], [])` on the first wait and `([sock], [], [])` on the second; assert `conn.send` was called twice with identical bytes (same MID and token) and the response is returned.
  - `test_request_stops_retransmitting_after_matching_empty_ack`: `recv` returns an empty ACK (`0x60, 0x00, mid_hi, mid_lo`) matching `client._mid`, followed by a `select` timeout (`([], [], [])`), followed by a separate `CON` response; assert the original request is NOT retransmitted after the matching empty ACK.
  - `test_stale_empty_ack_does_not_suppress_retransmit`: `recv` returns an empty ACK with a different MID (`client._mid - 1`), then `select` times out; assert the original request IS retransmitted.
  - `test_get_timeout_and_reconnect_log_at_debug_not_warning`: using `caplog` at `WARNING`, verify `_get()` on `SamsungACRequestError` and `_request_locked()` timeout-triggered reconnect emit no `WARNING` records (and do emit `DEBUG` records when captured at `DEBUG`).

- [ ] **Step 2: Run targeted tests to verify they fail**
  - Run: `.venv/bin/pytest tests/test_api.py -k "retransmit or stale_empty_ack or log_at_debug" -v`
  - Expected: FAIL.

- [ ] **Step 3: Implement CoAP `CON` retransmission and log-level downgrade in `custom_components/samsung_ac_local/api.py`**
  - Set `_recv_timeout: float = 2.0` and `_max_retries: int = 3`.
  - Update `_receive_response(self, retry_msg: bytes | None = None) -> tuple[str, Any]` to loop up to `self._max_retries` attempts with per-attempt deadline `_recv_timeout` (clamped by `overall_deadline`), retransmitting `retry_msg` on attempts `> 0` unless an empty ACK with `data[2:4] == struct.pack("!H", self._mid)` has already been received.
  - Pass `msg` from `_request_locked()` to `self._receive_response(msg)`.
  - Change `LOGGER.warning` to `LOGGER.debug` in `_get()` (`GET %s failed: %s`) and `_request_locked()` (`%d consecutive timeouts on %s; reconnecting to %s`).

- [ ] **Step 4: Run tests to verify they pass**
  - Run: `.venv/bin/pytest tests/test_api.py -v`
  - Expected: All tests in `tests/test_api.py` PASS.

- [ ] **Step 5: Commit and push**
  - Commit message: `fix: retransmit CoAP CON requests on timeout and quiet transient logs`

---

### Task 2: Resource-scoped partial-poll value retention in `api.py`

- **Review:** yes

**Files:**
- Modify: `custom_components/samsung_ac_local/api.py:185-275, 1015-1047`
- Test: `tests/test_api.py`

**Interfaces:**
- Consumes: `ACStatus`, `Resource`, `SamsungACClient._get`, `SamsungACClient.get_status`
- Produces:
  - `SamsungACClient.get_status(self, previous: ACStatus | None = None) -> ACStatus`
  - `_RESOURCE_FIELDS: dict[Resource, tuple[str, ...]]` (internal mapping in `api.py`)

- [ ] **Step 1: Write failing tests in `tests/test_api.py`**
  - `test_get_status_retains_previous_value_for_timed_out_resource`: previous `ACStatus` has `energy_wh=1234`, `supported_modes=[HvacMode.HEAT]`, `alarms=[{"code": "E1"}]`; current poll succeeds on `POWER`/`MODE`/`ALARMS` (returning `alarms=[]`) and times out on `ENERGY`; assert returned `ACStatus` keeps `energy_wh == 1234` while updating `alarms == []` (proving legitimately cleared fields are NOT stuck).
  - `test_get_status_copies_lists_from_previous_without_aliasing`: when `MODE` times out and `supported_modes` is copied from `previous`, mutating the returned `status.supported_modes` does not mutate `previous.supported_modes`.
  - `test_get_status_uses_desired_temperature_fallback_over_previous`: when `TEMPERATURES` fails/omits target temp and `TEMPERATURE_DESIRED` succeeds with `21.5`, assert `status.target_temperature == 21.5` (not `previous.target_temperature`).
  - `test_get_status_still_raises_on_total_failure_with_previous`: when zero CoAP responses arrive even with `previous` provided, `get_status(previous)` still disconnects and raises `SamsungACRequestError`.

- [ ] **Step 2: Run targeted tests to verify they fail**
  - Run: `.venv/bin/pytest tests/test_api.py -k "retains_previous or without_aliasing or fallback_over_previous or total_failure_with_previous" -v`
  - Expected: FAIL.

- [ ] **Step 3: Implement resource-scoped fallback in `custom_components/samsung_ac_local/api.py`**
  - Define `_RESOURCE_FIELDS: dict[Resource, tuple[str, ...]]` covering every polled `Resource`.
  - Track `self._failed_resources: set[Resource]` (cleared at start of `get_status()`, added on `SamsungACRequestError` in `_get()`, discarded on successful response in `_get()`).
  - Add helper `_restore_failed_fields(status: ACStatus, previous: ACStatus, failed_resources: set[Resource]) -> None` that copies fields for failed resources (shallow-copying list values, and for temperature resources only restoring `target_temperature`/`temperature_step` if `status.target_temperature is None` and `temperature_min`/`temperature_max` if still `None`).
  - Update `get_status(self, previous: ACStatus | None = None) -> ACStatus` to call `_restore_failed_fields` after polling (and after the mid-poll `power` re-poll) when `got_response` is `True` and `previous is not None`.

- [ ] **Step 4: Run tests to verify they pass**
  - Run: `.venv/bin/pytest tests/test_api.py -v`
  - Expected: All tests in `tests/test_api.py` PASS.

- [ ] **Step 5: Commit and push**
  - Commit message: `fix: retain last known values for timed-out resources on partial polls`

---

### Task 3: Coordinator 1-poll grace period and passing `self.data` in `coordinator.py`

- **Review:** yes

**Files:**
- Modify: `custom_components/samsung_ac_local/coordinator.py:1-100`
- Test: `tests/test_coordinator.py`

**Interfaces:**
- Consumes: `SamsungACClient.get_status(previous: ACStatus | None = None) -> ACStatus` (from Task 2)
- Produces:
  - `UNAVAILABLE_FAILURE_THRESHOLD = 2` in `coordinator.py`
  - `SamsungACCoordinator._async_update_data() -> ACStatus`

- [ ] **Step 1: Write/update failing tests in `tests/test_coordinator.py`**
  - Update `test_successful_update` to assert `client.get_status` is called with `coordinator.data` (via `partial` or argument to `async_add_executor_job`).
  - `test_single_transient_failure_keeps_previous_data_and_interval`: seed `coordinator.data = mock_status`; simulate 1 `SamsungACRequestError`; assert `_async_update_data()` returns `mock_status` (does NOT raise `UpdateFailed`), keeps `update_interval == DEFAULT_POLL_INTERVAL`, and logs at `DEBUG` (no `WARNING`/`ERROR`).
  - `test_second_consecutive_failure_raises_update_failed_and_backs_off`: seed `coordinator.data = mock_status`; 1st failure returns `mock_status` at 30s; 2nd consecutive failure raises `UpdateFailed` and backs off `update_interval` to 60s; subsequent failures back off `120s -> 240s -> 300s`; recovery resets `_consecutive_failures` and restores 30s.
  - `test_initial_refresh_failure_raises_immediately`: when `coordinator.data is None`, the very first failure raises `UpdateFailed` immediately.

- [ ] **Step 2: Run targeted tests to verify they fail**
  - Run: `.venv/bin/pytest tests/test_coordinator.py -v`
  - Expected: FAIL.

- [ ] **Step 3: Implement grace period and `previous` forwarding in `custom_components/samsung_ac_local/coordinator.py`**
  - Add `UNAVAILABLE_FAILURE_THRESHOLD = 2`.
  - Call `await self.hass.async_add_executor_job(self.client.get_status, self.data)`.
  - On `(SamsungACConnectionError, SamsungACRequestError)`:
    - Increment `self._consecutive_failures += 1`.
    - If `self.data is not None` and `self._consecutive_failures < UNAVAILABLE_FAILURE_THRESHOLD`: log at `DEBUG` and return `self.data` without changing `self.update_interval`.
    - Otherwise back off `self.update_interval` (`min(current * 2, cap)`) and raise `UpdateFailed(msg) from err`.

- [ ] **Step 4: Run tests to verify they pass**
  - Run: `.venv/bin/pytest tests/test_coordinator.py tests/test_entities.py -v`
  - Expected: PASS.

- [ ] **Step 5: Commit and push**
  - Commit message: `fix: tolerate one transient poll failure before marking entities unavailable`

---

### Task 4: Update documentation (`docs/requirements.md`, `docs/decisions.md`)

- **Review:** no

**Files:**
- Modify: `docs/requirements.md`
- Modify: `docs/decisions.md`

**Interfaces:** None (documentation only).

- [ ] **Step 1: Update docs**
  - Add `R8` and `R9` to `docs/requirements.md`.
  - Add `D5` to `docs/decisions.md` recording CoAP `CON` retransmission (`2.0s × 3`), resource-scoped partial-poll value retention, the 1-poll coordinator grace period (`UNAVAILABLE_FAILURE_THRESHOLD = 2`), and `DEBUG` logging for transient polling/reconnect events.

- [ ] **Step 2: Run full verification suite**
  - Run: `scripts/check`
  - Expected: `ruff check`, `ruff format --check`, `pytest`, and `scripts/check_links.py` all pass with 0 errors.

- [ ] **Step 3: Commit and push**
  - Commit message: `docs: record lossy-link resilience requirements and decision`
