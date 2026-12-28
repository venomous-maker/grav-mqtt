# grav-mqtt against paho-mqtt

Both clients do the same work against the same local broker: [`bench.grav`](bench.grav),
and [`bench.py`](bench.py) with paho-mqtt (Python's most used MQTT client):

1. 20,000 QoS 0 messages of 64 bytes are published, and a second client receives every one.
2. 2,000 QoS 1 publishes are made, each waiting for its PUBACK.
3. 2,000 QoS 2 publishes are made, each waiting for its PUBCOMP.

```bash
mosquitto -p 18830 &
grav bench.grav --release -o mqtt_bench --emit bin && ./mqtt_bench 18830
python3 bench.py 18830
```

Each prints the three times in milliseconds.

## Results

These are best-of-7 runs, alternating the two clients, against Mosquitto 2.1.2 on
localhost, with Grav 1.24.0-beta.7 and paho-mqtt 2.1.0. Times are in milliseconds
(lower is better); memory is peak RSS for the whole run.

| | grav-mqtt (`--release`) | paho-mqtt |
|---|---:|---:|
| 20,000 QoS 0, all received | **94** | 695 |
| 2,000 QoS 1, each acknowledged | **32** | 173 |
| 2,000 QoS 2, each completed | **57** | 268 |
| peak memory | **9.9 MB** | 99 MB |

QoS 1 and 2 are round trips to the broker, so those rows mostly measure each
client's turnaround per packet. grav-mqtt does no work it doesn't need there:
one write per packet, and a reading thread that answers acknowledgements as they
arrive.
