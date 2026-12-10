# Requirements

## Purpose

Reliable local control and monitoring of Samsung OCF air conditioners and heat pumps from Home Assistant without SmartThings cloud access.

## Functional requirements

- **R1:** Automatically discover the AC's DTLS port via plain CoAP `GET /oic/res` (with a CoAP token) on connect and reconnect, scanning `49152–49165` if `49154` does not answer, with an optional manual port override in setup and options.
- **R2:** Handle separate confirmable CoAP responses, empty ACKs, and stale queued datagrams without desynchronizing replies.
- **R3:** Support units that report HVAC mode only in `x.com.samsung.da.modes`, report setpoint only on `temperature/desired/0`, return `2.04` without `controlResponse`, or return `4.00` when writing the already-active HVAC mode.
- **R4:** Skip polling resources that return `4.04` for the lifetime of the current connection.

## Constraints

- **C1:** Public AGPLv3 repository — no personal data, LAN IPs, MACs, or credentials in code, tests, docs, or issues.
- **C2:** Only one concurrent DTLS session per AC is assumed.
