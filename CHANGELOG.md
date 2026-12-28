# Changelog

Every release of grav-mqtt, newest first. Each is a `vX.Y.Z` tag with a GitHub
release carrying its section; the `grav` line in `grav.toml` says which
compiler versions it builds with.

## Unreleased

## 0.1.0

The first release.

- `MqttClient` for MQTT 3.1.1 and 5.0, over TCP or TLS (`mqtt://`, `mqtts://`).
- QoS 0, 1 and 2 in both directions. `publish` waits for PUBACK or PUBCOMP.
- Subscriptions with handlers, `onMessage`, or an inbox read with `receive(timeoutMs)`.
- Wildcard and shared subscriptions; MQTT 5's noLocal, retainAsPublished and
  retainHandling options.
- Retained messages, wills, and persistent sessions (`clean=false`, `sessionExpiry`).
- MQTT 5 properties: content type, response topic, correlation data, message
  expiry and user properties, plus the broker's CONNACK properties.
- Keep-alive, and automatic reconnects with backoff. Subscriptions are made again
  when the broker kept no session, and unconfirmed QoS 1 and 2 messages are sent again.
- Everything the broker sends is checked: packet size (`maxPacketBytes`, 16 MB),
  UTF-8, wildcards in topics, QoS, properties, and leftover bytes.
- `Topic.matches`, `Topic.checkName` and `Topic.checkFilter`.
- Speed against paho-mqtt (Python), best of 7: 94 ms against 695 ms for 20,000
  QoS 0 messages, 32 ms against 173 ms for 2,000 QoS 1 publishes, and 57 ms
  against 268 ms for 2,000 QoS 2 publishes. Peak memory 9.9 MB against 99 MB.
