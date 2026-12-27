# Samsung AC Local

[![HACS](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://hacs.xyz)

Local control of Samsung OCF air conditioners via DTLS/CoAP - no cloud, no SmartThings dependency after initial pairing.

> [!IMPORTANT]
> This is a personal project built for my own Samsung AC. I'm sharing it publicly in case it helps someone else, but please keep in mind that I can't guarantee it will work with your setup. I won't necessarily respond to issues or feature requests, and I only plan to extend the integration as far as my own needs go. See [LICENSE](LICENSE) for details. If it works for you - awesome! If not - you're on your own.

## Features

- Direct local communication over DTLS (encrypted UDP)
- Persistent connection with ~50ms command latency
- Zero-config certificate - just enter the AC's IP address
- Full climate entity (HVAC modes, temperature, fan, swing, presets)
- WindFree, Sleep, Quiet, Smart, Speed, DryComfort preset modes
- Sensors: outdoor temperature, energy consumption, filter usage, WiFi RSSI
- Switches: display light, beep, air purify, auto-clean
- Binary sensors: cloud connection status, auto-clean activity, freeze wash activity
- Buttons: start/stop auto-clean cycle, start/stop freeze wash
- Only what your unit supports: an entity appears once the unit reports a value for it, so features your model lacks (freeze wash, AI sleep, display light, …) don't show as permanently unknown

## Requirements

- Home Assistant 2026.11 or newer
- Samsung OCF air conditioner (WindFree, AR series, etc.)
- AC must have been paired with SmartThings at least once (this provisions the necessary ACL)
- AC on the same local network as Home Assistant

## Installation

### HACS (recommended)

1. Add this repository as a custom repository in HACS
2. Install "Samsung AC Local"
3. Restart Home Assistant

### Manual

Copy `custom_components/samsung_ac_local` to your HA `config/custom_components/` directory.

## Configuration

1. Go to Settings > Devices & Services > Add Integration
2. Search for "Samsung AC Local"
3. Enter the AC's IP address (and optionally a DTLS port; leave blank to auto-discover via `/oic/res`)
4. The integration will test the connection during setup

That's it. No certificate generation or file management needed.

### Options

- **Polling interval** (default 30s): configurable via integration options after setup
- **DTLS port** (optional): leave blank to auto-discover via plain CoAP `/oic/res`, or enter an explicit port override

## How it works

The integration uses a bundled certificate that authenticates as the Samsung cloud server UUID.
Every Samsung OCF device trusts this UUID after SmartThings pairing. The AC does not verify
certificate chains - it only checks the UUID against its access control list.

After setup, the integration communicates directly with the AC over the local network.
SmartThings cloud control continues to work in parallel.

## Supported models

Tested on Samsung WindFree 2 (AR series) and ARTIK051-based Samsung OCF room air conditioners/heat pumps. Auto-discovers the DTLS port via plain CoAP `/oic/res` (default port 49154, fallback scan 49152–49165, or manual override).

## Credits

Based on [`karelkryda/ha-samsung-ac-local`](https://github.com/karelkryda/ha-samsung-ac-local) (GNU AGPLv3), originally built on reverse-engineering research of the Samsung OCF protocol, including BLE pairing flow capture and IoTivity protocol analysis.
