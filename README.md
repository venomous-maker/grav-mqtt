# grav-mqtt

An MQTT client for [Grav](https://github.com/venomous-maker/grav), for MQTT 3.1.1
and 5.0 brokers (Mosquitto, EMQX, HiveMQ, VerneMQ, AWS IoT, ...), over TCP or TLS.
It speaks the protocol itself: no C client library, no dlopen, just a `TcpStream`.

It covers QoS 0, 1 and 2 in both directions, retained messages, wills, persistent
sessions, wildcard and shared subscriptions, and MQTT 5's properties and
subscription options. It keeps itself alive and reconnects by itself, and it
checks everything a broker sends.

```typescript
import "std"
import "grav-mqtt"
use mqtt.*

fn main() {
    let c = MqttClient.open("mqtt://localhost:1883?clientId=thermostat")
    c.subscribe("rooms/+/temperature", 1, fn(m: MqttMessage) {
        print("${m.topic}: ${m.text()}")
    })
    c.publish("rooms/kitchen/temperature", "21.5", 1)      // returns once the broker has it
    c.publish("rooms/kitchen/heating", "on", 1, true)      // retained
    Async.sleepMs(1000)
    c.disconnect()
}
```

## Performance

These are best-of-7 runs against the same local Mosquitto 2.1 broker. Times are in
milliseconds (lower is better); memory is peak RSS. See [bench/](bench/) for how to run them.

| | grav-mqtt (`--release`) | paho-mqtt 2.1 (Python) |
|---|---:|---:|
| 20,000 QoS 0 messages, published and all received | **94** | 695 |
| 2,000 QoS 1 publishes, each waiting for its PUBACK | **32** | 173 |
| 2,000 QoS 2 publishes, each waiting for its PUBCOMP | **57** | 268 |
| peak memory | **9.9 MB** | 99 MB |

## Install

```bash
grav add /path/to/grav-mqtt          # or: grav add github.com/venomous-maker/grav-mqtt
```

**Required Grav:** 1.24.0-beta.8 or newer. Its std lets one thread read a TLS connection
while another writes to it, and lets any thread close it; with an older Grav, `mqtts://`
connections can be corrupted or reset, or hang. A client id made up for you also needs
OpenSSL (`libcrypto`) on the machine, as TLS does; give a `clientId` where there is none.

## Connecting

```typescript
let c = MqttClient.open("mqtts://user:secret@broker.example:8883?version=5&clientId=dev-7")
```

The URL has the form `mqtt://[user[:password]@]host[:port][?options]`. `mqtts://`
uses TLS. The port defaults to 1883, or 8883 for TLS. These options are accepted:

| option | meaning | default |
|---|---|---|
| `clientId` | the client identifier | `grav-` and 12 random hex digits, different in every process |
| `version` | `4` for MQTT 3.1.1, `5` for MQTT 5.0 | `4` |
| `keepAlive` | keep-alive interval in seconds; `0` turns it off | `60` |
| `clean` | `false` resumes the broker's session for this client id | `true` |
| `sessionExpiry` | MQTT 5: seconds the broker keeps the session after a disconnect | `0` |
| `timeout` | ms that `publish`, `subscribe` and `unsubscribe` wait for the broker | `10000` |
| `connectTimeout` | ms to connect and get CONNACK | `10000` |
| `reconnect` | `false` stops the client reconnecting by itself | `true` |

For everything else, build `MqttOptions` and pass it to `new MqttClient(options)`,
then call `connect()`. That covers a will, TLS settings, limits and reconnect
timing:

```typescript
let o = MqttClient.parseUrl("mqtts://broker.internal:8883?version=5")
o.tlsContext = TlsContext.client().trustFile("/etc/mqtt/ca.pem")   // your own CA
o.will = MqttMessage.text("devices/dev-7/status", "offline", 1, true)
o.reconnectMinMs = 500
let c = new MqttClient(o)
c.onConnect(fn(resumed: bool) { print("connected; session resumed: ${resumed}") })
c.onConnectionLost(fn(why: string) { print("lost: ${why}") })
c.connect()
```

A TLS connection with no `tlsContext` checks the broker against the system's
certificate authorities and its host name.

## Publishing

```typescript
c.publish("a/b", "text", 0)                         // QoS 0: written, not confirmed
c.publish("a/b", "text", 1)                         // waits for PUBACK
c.publish("a/b", "text", 2, true)                   // waits for PUBCOMP; retained
c.publishBytes("cam/1/frame", jpegBytes, 1)
```

- **QoS 1 and 2** return once the broker confirms. They throw `TimeoutError`
  after `timeout` ms, and `MqttError` when an MQTT 5 broker refuses, for example
  "not authorized" or "quota exceeded".
- **Several threads** may publish on one client at the same time (see [Threads](#threads)).

MQTT 5 properties go on the message:

```typescript
let m = MqttMessage.text("rpc/add", "{\"a\":1,\"b\":2}", 1)
m.props().contentType = "application/json"
m.props().responseTopic = "rpc/replies/dev-7"
m.props().correlationData = Bytes.fromString("req-42")
m.props().messageExpiry = 30
m.props().addUser("trace-id", "4bf92f35")
c.publishMessage(m)
```

## Subscribing and receiving

A received message goes to the first of these that applies:

1. **Subscription handlers.** Every subscription whose filter matches the topic and that has a
   handler gets the message. Handlers run on the client's reading thread, so a slow
   handler holds up the messages after it. Hand long work to another thread.
2. **`onMessage(handler)`.** If no subscription handler took the message, this handler gets it.
3. **The inbox.** With neither, the message waits for `receive(timeoutMs)`. The inbox holds
   `inboxSize` messages (1024 by default). When it is full, the client stops reading, and
   TCP holds the broker back until `receive` makes room.

```typescript
c.subscribe("sensors/#", 1, fn(m: MqttMessage) { store(m.topic, m.json()) })
c.subscribe("commands/dev-7")                  // QoS 0, to the inbox
let cmd = c.receive(5000)                      // null after 5 s with nothing
if (cmd != null) { run(cmd.text()) }
c.unsubscribe("sensors/#")
```

`subscribe` returns the QoS the broker granted, and throws `MqttError` when the
broker refuses. MQTT 5's subscription options go on an `MqttSubscription`:

```typescript
let s = new MqttSubscription("chat/room-1", 1)
s.noLocal = true                 // not our own messages back
s.retainAsPublished = true
s.retainHandling = 1             // retained messages only for a new subscription
s.handler = fn(m: MqttMessage) { show(m) }
c.subscribeWith(s)
```

Shared subscriptions (`$share/workers/jobs/#`) spread messages across a group's clients.

`Topic.matches(filter, topic)` applies MQTT's matching rules, for code that routes
messages itself. Like a broker, it doesn't let a filter that starts with a wildcard
match a `$SYS/...` topic.

## Sessions and reconnecting

When the connection drops, the client calls `onConnectionLost` and reconnects. It
waits `reconnectMinMs` (1 s) at first and twice as long after each failure, up
to `reconnectMaxMs` (30 s). Then:

- **Subscriptions:** they are made again if the broker kept no session. With `clean=false`
  and the same `clientId`, the broker keeps them, along with the QoS 1 and 2 messages that
  arrived while the client was away.
- **QoS 1 and 2 publishes:** those not yet confirmed are sent again, in order, marked DUP.
  A `publish(…, 1)` made while the connection is down waits for the reconnect, up to `timeout`.
- **QoS 0 publishes:** a `publish(…, 0)`, `subscribe` or `unsubscribe` made while the connection is
  down throws `NetError`. A `subscribe` or `unsubscribe` waiting for its answer when the connection
  drops also throws `NetError`.
- **Incoming QoS 2 messages** are delivered once. The client remembers their ids until the
  broker's PUBREL.

## Disconnecting

`disconnect()` says goodbye, so the broker doesn't publish the will, and then waits until
the broker has read everything and closed the connection. So the QoS 0 messages published
just before it reach the broker, even while other messages are still arriving.

- **Time limit:** a broker closes as soon as it reads the goodbye. One that doesn't is
  waited for at most `disconnectTimeoutMs` (an `MqttOptions` field, 5 seconds by default).
- **Messages not handed over yet** are dropped: those that had not reached a handler or the
  inbox. The client doesn't acknowledge them, so with `clean=false` the broker sends the
  QoS 1 and 2 ones again next time. What is in the inbox stays there for `receive()`.
- **During a reconnect** it ends that attempt too, and leaves no connection open.
- **In a handler** it works as anywhere else.

It stops the client's threads and makes waiting calls throw. A client is used for one
connection's lifetime: make a new one to connect again after `disconnect()`.

## Threads

A connected client has two threads of its own: one reads everything the broker sends and
runs the handlers, the other keeps the connection alive. TCP and TLS work the same way:

- **Publishing while receiving:** any thread may call `publish`, `subscribe`, `unsubscribe`,
  `receive` and `disconnect`. Packets go out whole, one at a time. Reading does not hold up
  a publish, not even while a large message is still arriving.
- **Closing:** `disconnect()` may come from any thread, also while others wait. A waiting
  `receive()` returns null, and a waiting `publish` or `subscribe` throws `NetError`.
- **A lost connection:** a `publish` stuck on a connection that the client drops fails
  at once, rather than at a timeout.
- **In a handler:** `publish` with QoS 1 or 2 doesn't wait for the broker's answer, which the
  same thread has to read. `subscribe` and `unsubscribe` throw `StateError` for that reason.

The client leaves the locking of the TLS session to Grav's std, hence the
[required Grav](#install).

## Keep-alive

With `keepAlive` set, the client sends PINGREQ when it has sent nothing for that
long. If the broker then answers nothing for `timeout` ms, the client drops the
connection and reconnects. An MQTT 5 broker's Server Keep Alive replaces the
client's own value.

## Limits and checks

- **Packet size:** a packet from the broker larger than `maxPacketBytes` (16 MB by default)
  ends the connection before any of it is read. MQTT 5 brokers are told the limit in CONNECT.
- **What the broker sends:** these end the connection as a `MqttProtocolError`:
  - a string that is not well-formed UTF-8 or that holds U+0000;
  - a topic with a wildcard;
  - QoS 3, or DUP set on a QoS 0 message;
  - a property the packet may not carry, or one repeated;
  - a topic alias (the client allows none);
  - bytes left over;
  - an unexpected packet.

  With reconnect on, the client then reconnects.
- **Broker limits:** with MQTT 5, the client follows the broker's Receive Maximum,
  Maximum QoS, Retain Available and Maximum Packet Size.
- **What the program sends:** topic names and filters are checked before anything is
  sent, and throw `ValueError`.

## Errors

| | thrown when |
|---|---|
| `MqttError` (`code`: the reason code) | the broker refuses a connection, subscription or publish, or disconnects the client (MQTT 5) |
| `MqttProtocolError` | the broker breaks the protocol (the connection ends) |
| `TimeoutError` | no answer within `timeout` |
| `NetError` | not connected, or the connection was lost |
| `ValueError` | a bad topic, filter, QoS or option |

Exceptions thrown by handlers go to `onError(fn(where, e))`. Without it, they are
printed to standard error. The client carries on either way.

## Not (yet) covered

These aren't supported yet:
- MQTT 5 enhanced authentication (AUTH packets);
- sending with topic aliases;
- WebSocket transport;
- persisting unconfirmed messages to disk across restarts of the program.

## Tests

```bash
grav test tests/mqtt.grav
```

The test file needs `mosquitto`, `mosquitto_passwd` and `openssl` on PATH. It
starts its own brokers on free ports: plain, with a password file, and with TLS
using a certificate authority it creates. It also runs a fake broker that breaks
the protocol in several ways. The tests also pass with `-O2`, `--sanitize` and `--race`.

## License

MIT
