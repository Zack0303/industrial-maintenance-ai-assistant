"""No-cache publisher outage with actual local MQTT and TimescaleDB."""
import asyncio
import json
import os
import subprocess
import sys
import time
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch
from industrial_mvp.contracts import wire_record
from simulator.industrial_m1 import generate

ROOT=Path(__file__).resolve().parents[2]
@unittest.skipUnless(os.getenv('INDUSTRIAL_TEST_DSN') and os.getenv('INDUSTRIAL_TEST_MQTT')=='1','requires local synthetic MQTT and TimescaleDB')
class MQTTSourceLossIntegration(unittest.TestCase):
    def test_uncached_device_samples_remain_missing_after_reconnect(self):
        import paho.mqtt.client as mqtt
        from industrial_mvp.store import PostgresStore
        from industrial_mvp.investigation_graph import run_graph
        dsn=os.environ['INDUSTRIAL_TEST_DSN'];scenario='source-loss-'+uuid.uuid4().hex
        fixture=[wire_record(r) for r in generate(42)['normalized'] if r['scenario_id']=='normal' and r['equipment_id']=='P-101' and r['metric'] in ('bearing_temp','run_state') and int(r['event_id'][-2:])<6]
        for row in fixture:row['scenario_id']=scenario
        consumer=subprocess.Popen([sys.executable,'-B','-m','industrial_mvp.mqtt','consume'],cwd=str(ROOT),env={**os.environ,'INDUSTRIAL_DSN':dsn},stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        publisher=None
        def start():
            client=mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
            client.connect('127.0.0.1',1883,60);client.loop_start();return client
        def publish(client,row):
            info=client.publish('synthetic/P-101/'+row['metric'],json.dumps(row),qos=1)
            info.wait_for_publish(timeout=5);self.assertTrue(info.is_published())
        def query(metric):
            store=PostgresStore(dsn)
            try:return store.query(scenario,'P-101',metric,'2026-01-01T00:00:00Z','2026-01-01T00:00:06Z')['records']
            finally:store.close()
        def wait_for(predicate):
            deadline=time.monotonic()+10
            while time.monotonic()<deadline:
                if predicate():return
                if consumer.poll() is not None:raise RuntimeError('consumer exited')
                time.sleep(.1)
            self.fail('timeout waiting for data')
        try:
            publisher=start()
            first=next(row for row in fixture if row['metric']=='bearing_temp' and row['event_id'].endswith(':00'))
            deadline=time.monotonic()+10
            while not query('bearing_temp') and time.monotonic()<deadline:
                publish(publisher,first);time.sleep(.2)
            wait_for(lambda:len(query('bearing_temp'))==1)
            for row in fixture:
                if int(row['event_id'][-2:]) in (0,1):publish(publisher,row)
            wait_for(lambda:len(query('bearing_temp'))==2 and len(query('run_state'))==2)
            publisher.disconnect();publisher.loop_stop();publisher=None
            # The simulated device has no persistent buffer: ticks 02 and 03 are not published.
            publisher=start()
            for row in fixture:
                if int(row['event_id'][-2:]) in (4,5):publish(publisher,row)
            wait_for(lambda:len(query('bearing_temp'))==4 and len(query('run_state'))==4)
            self.assertEqual({r['event_id'][-2:] for r in query('bearing_temp')},{'00','01','04','05'})
            with patch.dict(os.environ,{'INDUSTRIAL_DSN':dsn}):
                report=asyncio.run(run_graph(scenario,'P-101','2026-01-01T00:00:00Z','2026-01-01T00:00:06Z'))
            quality=next(q for q in report['data_quality'] if q['metric']=='bearing_temp')
            self.assertEqual(quality['missing_seconds'],2)
            self.assertEqual(report['hypotheses'],[])
            self.assertTrue(any('missing' in gap for gap in report['gaps']))
        finally:
            if publisher is not None:publisher.disconnect();publisher.loop_stop()
            consumer.terminate();consumer.wait(timeout=5)
