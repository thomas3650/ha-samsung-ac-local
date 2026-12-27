# Spec: Native Climate Temperature Attributes

- **Issue:** [#18](https://github.com/thomas3650/ha-samsung-ac-local/issues/18)
- **Date:** 2026-12-27
- **Requirements:** none new; the climate entity behaves as before

## Problem

Home Assistant logs three warnings on every start because `SamsungACClimateEntity` uses `_attr_temperature_unit`, `_attr_current_temperature` and `_attr_target_temperature`. They stop working in 2027.11. Their `_attr_native_*` replacements exist from 2026.11.0.

## Approaches considered

1. **New names only (chosen by the owner).** Three changed lines. Raises the minimum to 2026.11.0, and the tests must run on a Home Assistant newer than the test library supports.
2. **Old and new names together.** Keeps 2026.3 and the current test setup, at the cost of about 20 lines of compatibility code to remove later.

## Design

- Rename the three attributes in `climate.py` and raise `hacs.json` to `2026.11.0`.
- Test on the newest Home Assistant, with the workaround described in [D6](../../decisions.md).
- Pin `habluetooth`, which currently breaks every test in a fresh install.

## Done when

A test that loads the climate platform and sets up the entity finds no deprecation warning, and the existing temperature tests pass.
