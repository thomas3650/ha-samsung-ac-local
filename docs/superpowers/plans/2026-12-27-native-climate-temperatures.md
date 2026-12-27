# Native Climate Temperature Attributes Implementation Plan

**Spec:** [`docs/superpowers/specs/2026-12-27-native-climate-temperatures.md`](../specs/2026-12-27-native-climate-temperatures.md)

## Task 1: Test on the newest Home Assistant

- **Review:** yes
- Pin `homeassistant`, `habluetooth` and the test library in `requirements.txt`.
- Add the uv override and plugin order to `pyproject.toml`, and the shim to `tests/conftest.py`.
- Install with uv in `scripts/setup`.
- Check: the existing tests pass in a fresh environment.

## Task 2: Use the native attributes

- **Review:** yes
- Add a failing test that no deprecation warning is logged.
- Rename the three attributes in `climate.py`; raise the minimum in `hacs.json`.
- Add decision D6.
- Check: `scripts/check` passes.
