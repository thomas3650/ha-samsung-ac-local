# Architecture

## Parts

| Part | Path | Responsibility |
|---|---|---|
| OCF/DTLS client | `custom_components/samsung_ac_local/api.py`, `const.py`, `cert.py` | Plain CoAP `/oic/res` port discovery, persistent DTLS/CoAP transport, CBOR encoding/decoding, and resource polling/writes |
| Coordinator & entry | `custom_components/samsung_ac_local/__init__.py`, `coordinator.py`, `data.py`, `config_flow.py` | Home Assistant config/options flow, lifecycle setup/unload, and periodic state polling |
| Entity platforms | `custom_components/samsung_ac_local/climate.py`, `sensor.py`, `binary_sensor.py`, `switch.py`, `button.py` | Home Assistant entities translating `ACStatus` and `DeviceInfo` to HA state and calling client setters; `entity.py` adds each entity once its `ACStatus` field has a value |

## Boundaries

- Only `api.py` speaks UDP, DTLS, CoAP, and CBOR. Entity platforms and `coordinator.py` consume typed dataclasses (`ACStatus`, `DeviceInfo`) and enums from `const.py`.
- `api.py` has no dependency on `homeassistant.*` and is tested purely as a standalone Python module.

## Contracts

| Border | Direction | Protocol / Type |
|---|---|---|
| Integration -> Samsung AC (discovery) | Outbound | Plain CoAP over UDP (`GET /oic/res` with 1-byte token) on port `49154` (fallback scan `49152–49165`); a block-wise reply (Block2, RFC 7959) is fetched block by block with the same token, which IoTivity uses to tie the blocks together |
| Integration -> Samsung AC (control/poll) | Outbound | DTLS/CoAP with CBOR payloads on discovered or configured UDP port (single concurrent session per AC) |
| Entities -> Coordinator/Client | Internal | `ACStatus`, `DeviceInfo`, `SamsungACClient` public getters/setters |

## Where data lives

| Store | Owner | Personal data |
|---|---|---|
| Home Assistant config entry (`host`, optional `port`, `poll_interval`) | Home Assistant | Local LAN IP address (stays inside the user's HA instance, never committed) |
| Bundled Samsung cloud client certificate (`cert.py`) | Integration | None (public Samsung OCF global cloud UUID certificate) |
