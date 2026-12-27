# Mode Option Temperatures Implementation Plan

**Spec:** [`docs/superpowers/specs/2026-12-27-mode-option-temperatures.md`](../specs/2026-12-27-mode-option-temperatures.md)

Both tasks are small, so the main session builds them. Each ends with a commit and a push.

## Task 1: Decode the outdoor temperature as raw minus 55

- **Review:** yes
- In `tests/test_api.py`, replace `test_outdoor_temp_fahrenheit_to_celsius` with a parametrized test: raw `54`, `55` and `60` give −1, 0 and 5 °C. Run it and see it fail.
- Correct the two other tests that expect the Fahrenheit result: raw `95` becomes 40 °C in `test_multiple_options_parsed`, and raw `86` becomes 31 °C in `test_mode_polling`.
- Add `OUTDOOR_TEMP_OFFSET = 55` to `const.py`, with a comment that the raw value is Celsius plus this offset. Use it in `_parse_mode_options` in `api.py`.
- Add decision D7: the offset, the evidence from the spec, and that it comes from one unit.
- Check: `scripts/check` passes.

## Task 2: Remove the AI temperature sensor

- **Review:** yes
- In `tests/test_entities.py`, replace `test_ai_temperature` with a test that parses `AiTemp_240` into the mocked status, sets up the integration, and finds no `ai_temperature` sensor in the entity registry. Run it and see it fail.
- Remove `ai_temperature` from `ACStatus`, `_RESOURCE_FIELDS` and `_parse_mode_options` in `api.py`, from `sensor.py`, and from `translations/en.json`.
- Remove what tested it: `test_ai_temp_divided_by_ten`, the `AiTemp` part of `test_multiple_options_parsed`, and the value in `tests/conftest.py`.
- Check: `scripts/check` passes, and `ai_temperature` appears only in the new test.

## Before the PR is ready

- `full-reviewer` reads the whole branch.
- The PR description says that the user deletes the old AI temperature entity once.

## After the release

- The owner compares the outdoor sensor with the separate outdoor sensor. They should agree within about 1 °C.
