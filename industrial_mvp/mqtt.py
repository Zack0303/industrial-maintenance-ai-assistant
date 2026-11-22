"""Local synthetic MQTT publisher/consumer. QoS 1 does not guarantee end-to-end exactly once."""
import argparse
import json
import os
import threading
from industrial_mvp.contracts import DEVICES, wire_record
from industrial_mvp.store import PostgresStore
from simulator.industrial_m1 import generate

def topic_for(record):
    return 'synthetic/{}/{}'.format(record['equipment_id'], record['metric'])

def topic_matches(topic, payload):
    return isinstance(payload, dict) and topic == 'synthetic/{}/{}'.format(payload.get('equipment_id'), payload.get('metric'))

def run_publisher(host, port, scenario, seed):
    import paho.mqtt.client as mqtt
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    client.connect(host, port, 60)
    client.loop_start()
    try:
        for record in generate(seed)['normalized']:
            if record['scenario_id'] != scenario:
                continue
            msg = client.publish(topic_for(record), json.dumps(wire_record(record)), qos=1)
            msg.wait_for_publish(timeout=10)
            if not msg.is_published():
                raise RuntimeError('publish timed out; no durable publisher queue')
    finally:
        client.disconnect()
        client.loop_stop()

def run_consumer(host, port, dsn, client_id="industrial-synthetic-consumer", ephemeral=False):
    import paho.mqtt.client as mqtt
    store = PostgresStore(dsn)
    failed = threading.Event()
    # Stable client ID plus persistent session allows broker-queued QoS 1 redelivery
    # after a consumer disconnect; broker and publisher persistence are separate concerns.
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=client_id, clean_session=ephemeral, manual_ack=True)
    def on_connect(client, userdata, flags, reason_code, properties):
        if reason_code.is_failure:
            failed.set()
            client.disconnect()
        else:
            client.subscribe('synthetic/+/+', qos=1)
    def on_message(client, userdata, message):
        try:
            # Preserve even invalid and misrouted payloads as raw delivery.
            try:
                body = json.loads(message.payload)
            except (ValueError, UnicodeDecodeError):
                body = None
            source = 'mqtt' if topic_matches(message.topic, body) else 'mqtt-topic-mismatch'
            store.ingest(message.payload, source, message.topic)
            client.ack(message.mid, message.qos)
        except Exception as exc:
            print('Database processing failed; disconnecting without acknowledgement:', exc, flush=True)
            failed.set()
            client.disconnect()
    client.on_connect, client.on_message = on_connect, on_message
    try:
        client.connect(host, port, 60)
        client.loop_forever(retry_first_connection=True)
    finally:
        store.close()
    if failed.is_set():
        raise RuntimeError('MQTT consumer stopped before acknowledgement')

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('publish','consume'))
    parser.add_argument('--host', default='127.0.0.1')
    parser.add_argument('--port', type=int, default=1883)
    parser.add_argument('--scenario', choices=('normal','sustained','jump','freeze','offline','insufficient'), default='normal')
    parser.add_argument('--seed', type=int, default=42)
    parser.add_argument('--client-id', default='industrial-synthetic-consumer')
    parser.add_argument('--ephemeral', action='store_true', help='Use a temporary non-durable consumer session')
    args = parser.parse_args()
    if args.action == 'publish':
        run_publisher(args.host, args.port, args.scenario, args.seed)
    else:
        run_consumer(args.host, args.port, os.environ.get('INDUSTRIAL_DSN', 'postgresql://industrial@127.0.0.1:5432/industrial'), args.client_id, args.ephemeral)

if __name__ == '__main__': main()
