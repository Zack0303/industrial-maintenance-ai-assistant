"""Compare identical synthetic measurements over actual local MQTT and OPC UA."""
import asyncio
import json
import os
import socket
import subprocess
import sys
import time
import unittest
import uuid
from unittest.mock import patch
from industrial_mvp.contracts import wire_record
from simulator.industrial_m1 import generate

@unittest.skipUnless(os.getenv('INDUSTRIAL_TEST_DSN') and os.getenv('INDUSTRIAL_TEST_OPCUA')=='1' and os.getenv('INDUSTRIAL_TEST_MQTT')=='1','requires dedicated local synthetic MQTT, OPC UA and TimescaleDB')
class CrossProtocolIntegration(unittest.TestCase):
    def test_equivalent_sustained_window(self):
        async def run():
            import paho.mqtt.client as mqtt
            from industrial_mvp.opcua import make_server
            from industrial_mvp.opcua_stream import subscribe_forever, write_tick
            from industrial_mvp.store import PostgresStore
            from industrial_mvp.investigation_graph import run_graph
            from pathlib import Path
            root=Path(__file__).resolve().parents[2]
            with socket.socket() as probe:
                probe.bind(('127.0.0.1',0));port=probe.getsockname()[1]
            endpoint='opc.tcp://127.0.0.1:{}/industrial/'.format(port)
            prefix='cross-'+uuid.uuid4().hex
            ua_scenario=prefix+'-ua';mqtt_scenario=prefix+'-mqtt'
            dsn=os.environ['INDUSTRIAL_TEST_DSN']
            server=await make_server('sustained',0,endpoint,ua_scenario)
            await server.start()
            stop=asyncio.Event();ready=asyncio.Event();events=[]
            task=asyncio.create_task(subscribe_forever(dsn,endpoint,stop,events.append,ready,retry_delay=.1,check_interval=.1))
            process=subprocess.Popen([sys.executable,'-B','-m','industrial_mvp.mqtt','consume'],cwd=str(root),env={**os.environ,'INDUSTRIAL_DSN':dsn},stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            publisher=mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
            publisher.connect('127.0.0.1',1883,60);publisher.loop_start()
            rows=[wire_record(r) for r in generate(42)['normalized'] if r['scenario_id']=='sustained' and r['equipment_id']=='P-101' and r['metric'] in ('bearing_temp','run_state')]
            for r in rows:r['scenario_id']=mqtt_scenario
            def read(scenario,metric):
                store=PostgresStore(dsn)
                try:return store.query(scenario,'P-101',metric,'2026-01-01T00:00:00Z','2026-01-01T00:00:12Z')['records']
                finally:store.close()
            async def wait_for(predicate):
                for _ in range(150):
                    if predicate():return
                    if task.done() or process.poll() is not None:raise RuntimeError('subscriber stopped')
                    await asyncio.sleep(.1)
                self.fail('timed out waiting for synthetic measurements')
            def publish(row):
                msg=publisher.publish('synthetic/P-101/'+row['metric'],json.dumps(row),qos=1)
                msg.wait_for_publish(timeout=5)
                self.assertTrue(msg.is_published())
            try:
                await asyncio.wait_for(ready.wait(),10)
                await wait_for(lambda:len(read(ua_scenario,'bearing_temp'))==1)
                deadline=time.monotonic()+10
                while not read(mqtt_scenario,'bearing_temp') and time.monotonic()<deadline:
                    publish(rows[0]);await asyncio.sleep(.2)
                await wait_for(lambda:len(read(mqtt_scenario,'bearing_temp'))==1)
                for row in rows:publish(row)
                for tick in range(1,12):
                    await write_tick(server,'sustained',tick,ua_scenario)
                    await wait_for(lambda:len(read(ua_scenario,'bearing_temp'))==tick+1)
                await wait_for(lambda:len(read(mqtt_scenario,'bearing_temp'))==12 and len(read(mqtt_scenario,'run_state'))==12 and len(read(ua_scenario,'run_state'))==12)
                for metric in ('bearing_temp','run_state'):
                    self.assertEqual([(r['source_timestamp'],r['value'],r['unit']) for r in read(ua_scenario,metric)],[(r['source_timestamp'],r['value'],r['unit']) for r in read(mqtt_scenario,metric)])
                with patch.dict(os.environ,{'INDUSTRIAL_DSN':dsn}):
                    ua_report=await run_graph(ua_scenario,'P-101','2026-01-01T00:00:00Z','2026-01-01T00:00:12Z')
                    mqtt_report=await run_graph(mqtt_scenario,'P-101','2026-01-01T00:00:00Z','2026-01-01T00:00:12Z')
                self.assertEqual(len(ua_report['hypotheses']),1)
                self.assertEqual(len(mqtt_report['hypotheses']),1)
                self.assertEqual(ua_report['quality_findings'],mqtt_report['quality_findings'])
                self.assertEqual([x['status'] for x in ua_report['tool_trace']],['ok']*6)
                self.assertTrue(all(r['source']=='opcua' for r in ua_report['evidence_records']))
                self.assertTrue(all(r['source']=='mqtt' for r in mqtt_report['evidence_records']))
            finally:
                stop.set()
                try: await asyncio.wait_for(task,10)
                finally:
                    await server.stop();process.terminate();process.wait(timeout=5)
                    publisher.disconnect();publisher.loop_stop()
        asyncio.run(run())
