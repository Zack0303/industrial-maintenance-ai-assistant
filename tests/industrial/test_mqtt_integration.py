"""Run only against the project's dedicated local synthetic broker and test database."""
import json
import os
import subprocess
import sys
import time
import unittest
import uuid
from industrial_mvp.contracts import wire_record
from simulator.industrial_m1 import generate

@unittest.skipUnless(os.getenv('INDUSTRIAL_TEST_DSN') and os.getenv('INDUSTRIAL_TEST_MQTT') == '1', 'requires dedicated synthetic MQTT and TimescaleDB services')
class MQTTIntegration(unittest.TestCase):
    def test_consumer_disconnect_queues_and_replays(self):
        import paho.mqtt.client as mqtt
        import psycopg
        scenario = 'mqtt-test-' + uuid.uuid4().hex
        records = [wire_record(r) for r in generate(42)['normalized'] if r['scenario_id'] == 'normal' and r['equipment_id']=='P-101' and r['metric']=='bearing_temp'][:2]
        for r in records: r['scenario_id'] = scenario
        client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
        client.connect('127.0.0.1',1883,60)
        client.loop_start()
        process = None
        def publish(item):
            msg = client.publish('synthetic/P-101/bearing_temp', json.dumps(item), qos=1)
            msg.wait_for_publish(timeout=5)
            self.assertTrue(msg.is_published())
        def count():
            with psycopg.connect(os.environ['INDUSTRIAL_TEST_DSN']) as conn:
                return conn.execute('SELECT count(*) FROM industrial.measurements WHERE scenario_id=%s', (scenario,)).fetchone()[0]
        def wait_for(expected):
            deadline = time.monotonic() + 10
            while time.monotonic() < deadline:
                if count() == expected: return
                time.sleep(0.1)
            self.fail('Timed out waiting for {} measurements'.format(expected))
        def start():
            return subprocess.Popen([sys.executable, '-B', '-m', 'industrial_mvp.mqtt', 'consume'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env={**os.environ, 'INDUSTRIAL_DSN':os.environ['INDUSTRIAL_TEST_DSN']})
        try:
            process = start()
            # Repeated publishes ensure the durable subscription exists; idempotency
            # means only one normalized event can be stored.
            deadline = time.monotonic()+10
            while count() == 0 and time.monotonic()<deadline:
                self.assertIsNone(process.poll(), 'consumer exited unexpectedly')
                publish(records[0]); time.sleep(0.2)
            wait_for(1)
            process.terminate(); process.wait(timeout=5); process = None
            publish(records[1])  # consumer offline, broker keeps QoS 1 subscription
            self.assertEqual(count(),1)
            process = start()
            wait_for(2)
            publish(records[1])
            deadline=time.monotonic()+5
            while time.monotonic()<deadline:
                with psycopg.connect(os.environ['INDUSTRIAL_TEST_DSN']) as conn:
                    duplicates = conn.execute("SELECT count(*) FROM industrial.deliveries WHERE status='duplicate' AND position(%s::bytea in payload) > 0", (scenario.encode('utf-8'),)).fetchone()[0]
                if duplicates: break
                time.sleep(.1)
            self.assertTrue(duplicates)
            self.assertEqual(count(), 2)
        finally:
            if process is not None:
                process.terminate(); process.wait(timeout=5)
            client.disconnect(); client.loop_stop()
