# Requirements

## Purpose

Reliable local control and monitoring of Samsung OCF air conditioners and heat pumps from Home Assistant without SmartThings cloud access.

## Functional requirements

- **R1:** Automatically discover the AC's DTLS port via plain CoAP `GET /oic/res` (with a CoAP token) on connect and reconnect, scanning `49152–49165` if `49154` does not answer, with an optional manual port override in setup and options.
- **R2:** Handle separate confirmable CoAP responses, empty ACKs, and stale queued datagrams without desynchronizing replies.
- **R3:** Support units that report HVAC mode only in `x.com.samsung.da.modes`, report setpoint only on `temperature/desired/0`, return `2.04` without `controlResponse`, or return `4.00` when writing the already-active HVAC mode.
- **R4:** Skip polling resources that return `4.04` for the lifetime of the current connection.
- **R5:** Create a sensor, binary sensor, switch or button only once the unit has reported a value for its status field, and add it later if the value first arrives on a later poll; an entity already in the entity registry is always created.
- **R6:** Recover automatically from a stale DTLS session on consecutive request timeouts by tearing down the session and reconnecting (including `/oic/res` DTLS port re-discovery when auto-discovery is enabled), with exponential backoff on repeated poll failures until communication resumes.
- **R7:** Mark all entities `unavailable` when a status poll receives no responses from the unit, rather than returning an empty `ACStatus` that reports sensors as `unknown` and the climate entity as `off`.
- **R8:** Retransmit confirmable CoAP (`CON`) requests with the same Message ID and token on UDP receive timeout before declaring failure (stopping retransmission once an empty ACK for that Message ID arrives), preserving the 6s per-request timeout ceiling.
- **R9:** Retain last known field values for individual resources that time out during a partial poll, tolerate one consecutive failed poll (~30–60s at the default 30s interval) before marking entities `unavailable` once initial data exists, and log transient poll timeouts and automatic reconnects at `DEBUG` rather than `WARNING`.
- **R10:** Report the outdoor temperature in Celsius, decoded from the `OutdoorTemp` mode option as the raw value minus 55.

## Constraints

- **C1:** Public AGPLv3 repository — no personal data, LAN IPs, MACs, or credentials in code, tests, docs, or issues.
- **C2:** Only one concurrent DTLS session per AC is assumed.
