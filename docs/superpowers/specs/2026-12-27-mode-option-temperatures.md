# Spec: Correct Outdoor Temperature, No AI Temperature Sensor

- **Issue:** [#31](https://github.com/thomas3650/ha-samsung-ac-local/issues/31)
- **Date:** 2026-12-27
- **Requirements:** R10 (new, in [`requirements.md`](../../requirements.md))

## Problem

Two values from the options array on `mode/vs/0` become misleading temperature sensors:

1. **Outdoor temperature.** `_parse_mode_options` reads `OutdoorTemp_<n>` as Fahrenheit. The raw value is Celsius plus 55. Raw `60` shows as 15.6 °C when it is 5 °C outside.
2. **AI temperature.** `AiTemp` reported 24.0 °C in a room at about 11 °C. Home Assistant includes every `temperature` sensor in an area's average, so it skews the room's temperature. Nobody here uses it.

## Evidence for the offset

Two weeks of readings from one heat pump, next to a separate outdoor sensor:

| Raw | Read as Fahrenheit | Raw − 55 | Outdoor sensor |
|---|---|---|---|
| 54 | 12.2 °C | −1 °C | −1.4 °C |
| 58 | 14.4 °C | 3 °C | 2.8 °C |
| 60 | 15.6 °C | 5 °C | 5.1 °C |
| 63 | 17.2 °C | 8 °C | 7.8 °C |

One raw step matches one degree Celsius, not one degree Fahrenheit, so a different offset on the Fahrenheit formula cannot explain the readings. The two formulas agree near 29 °C, so the error hardly shows in summer.

The evidence covers one unit and outdoor temperatures from about −1 to 8 °C.

## Approaches considered

**Outdoor temperature**

1. **Always subtract 55 (recommended).** One changed line.
2. **An option to choose the formula.** Rejected: no unit is known to send Fahrenheit, and the user would have to work out which one theirs sends.

**AI temperature**

1. **Remove the sensor and its field (recommended).**
2. **Keep it, but disabled by default.** Rejected: it stays enabled where it is already registered, and keeps code nobody uses.

## Design

- **`api.py`:** `OutdoorTemp` becomes `raw - 55`, with the offset as a named constant. The `AiTemp` branch, `ACStatus.ai_temperature` and its entry in `_RESOURCE_FIELDS` go.
- **`sensor.py` and `translations/en.json`:** the `ai_temperature` entries go.
- The outdoor sensor keeps its unique ID, unit and device class, so its entity ID and history stay.
- The AI sleep entities are separate and stay.

## What the user sees

- The outdoor temperature drops to the right value at the first poll after the update. Values already recorded stay wrong.
- The old AI temperature entity stays in the entity registry until the user deletes it once, as in [D3](../../decisions.md).

## Docs

- `requirements.md`: R10.
- `decisions.md`: D7, the offset of 55 and why it replaces the Fahrenheit formula.

## Done when

- Tests show raw `54`, `55` and `60` as −1, 0 and 5 °C.
- A test shows that an `AiTemp` option creates no sensor.
- After the update, the outdoor sensor on the owner's unit is within about 1 °C of the separate outdoor sensor.
