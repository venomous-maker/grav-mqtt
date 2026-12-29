# Changelog

Every release of grav-mqtt, newest first. Each is a `vX.Y.Z` tag with a GitHub
release carrying its section; the `grav` line in `grav.toml` says which
compiler versions it builds with.

## Unreleased

## 0.2.1 (2026-12-29)

- Needs grav 1.25.0 or later, and the new releases of the packages it depends on.

## 0.2.0 (2026-12-29)

- **Requires Grav 1.24.0-beta.8**, whose std makes one TLS session safe to use from several
  threads.
- **Fixed: every process made up the same client id.** It came from `Random`, which starts from
  the same seed each time, so two programs that gave no `clientId` took over each other's
  session. It now comes from `Crypto.randomBytes` (which needs OpenSSL's libcrypto).
- **Fixed: `disconnect()` could lose the last QoS 0 messages and set off the will** while
  messages were still arriving: closing then reset the connection. It now ends only the
  sending side and reads until the broker closes, for `disconnectTimeoutMs` (new in
  `MqttOptions`, 5 seconds) at most. Messages that had not reached a handler or the inbox by
  then are dropped, unacknowledged.
- **Fixed: `disconnect()` hung** when the inbox was full and nobody called `receive()`.
- **Fixed: `disconnect()` during a reconnect** could leave the new connection open. That
  connection now gets a goodbye and is closed.
- Faster: 29% fewer instructions in the benchmark. Packets are taken out of
  larger reads, and a PUBLISH is built in one buffer. New: `Packet.publish`, `MqttInput`.
- The constants of `PacketType` and `Packet` are `static const`: they can no longer be assigned.
- Over TLS, the client leaves the locking of the session to Grav's std. The reading thread no
  longer polls the socket itself or holds the write lock while it reads a packet, so a large
  message that is still arriving does not hold up a publish.
- A connection that is dropped is closed at once, which fails a publish still waiting to
  write to it. The client used to wait for that write to end first: without a keep-alive,
  for ever.
- Tests: publishing and receiving at once over TLS, `disconnect()` from another thread while
  the client waits to read, and connections dropped while a read or a write waits.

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
