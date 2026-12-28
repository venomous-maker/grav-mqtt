# The same work as bench.grav, with paho-mqtt (2.x):  python3 bench.py PORT
import os, sys, threading, time
import paho.mqtt.client as mqtt
port = int(sys.argv[1]) if len(sys.argv) > 1 else int(os.environ.get("MQTT_PORT", "1883"))
n, m = 20000, 2000
payload = b"x" * 64
got = 0
done = threading.Event()
def on_message(c, u, msg):
    global got
    got += 1
    if got == n: done.set()
sub = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
sub.on_message = on_message
sub.connect("127.0.0.1", port)
sub.subscribe("bench/q0", 0)
sub.loop_start()
pub = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
pub.connect("127.0.0.1", port)
pub.loop_start()
time.sleep(0.2)
t0 = time.monotonic()
for i in range(n): pub.publish("bench/q0", payload, 0)
done.wait(60)
q0 = time.monotonic() - t0
t1 = time.monotonic()
for i in range(m): pub.publish("bench/q1", payload, 1).wait_for_publish()
q1 = time.monotonic() - t1
t2 = time.monotonic()
for i in range(m): pub.publish("bench/q2", payload, 2).wait_for_publish()
q2 = time.monotonic() - t2
print(int(q0 * 1000), int(q1 * 1000), int(q2 * 1000))
pub.disconnect(); sub.disconnect()
