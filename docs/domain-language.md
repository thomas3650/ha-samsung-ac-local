# Domain language

## OCF / DTLS client

| Term | Meaning |
|---|---|
| Plain CoAP port | Unencrypted UDP port serving `/oic/res` resource discovery (commonly `49154`) |
| DTLS port | Encrypted UDP port carrying CoAP control and polling traffic |
| Separate CON response | A confirmable CoAP reply sent after an empty ACK (`0.00`) that must be acknowledged to stop retransmissions |
| Unsupported resource | A CoAP resource that returned `4.04` on the current connection and is skipped until reconnect |

## Integration

| Term | Meaning |
|---|---|
| Config entry | Home Assistant entry holding `host`, optional `port`, and `options` (`poll_interval`, optional `port`) |
| Auto-discovery | Leaving `port` unset so the client discovers the DTLS port via `/oic/res` on connect/reconnect |
