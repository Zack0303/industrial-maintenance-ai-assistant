"""Load reproducible synthetic demonstration scenarios via a temporary MQTT consumer."""
import json
import os
import subprocess
import sys
import time
import uuid
from pathlib import Path
from industrial_mvp.contracts import parse_time, wire_record
from simulator.industrial_m1 import generate, SCENARIOS

ROOT=Path(__file__).resolve().parents[1]

def seed(dsn, timeout=45):
    import psycopg
    import paho.mqtt.client as mqtt
    records={name:[] for name in SCENARIOS}
    for row in generate(42)['normalized']:
        data=wire_record(row);data['scenario_id']='demo-v1-'+row['scenario_id']
        records[row['scenario_id']].append(data)
    publisher=mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    consumer=None
    client_id='demo-seed-'+uuid.uuid4().hex[:12]
    def publish(row):
        message=publisher.publish('synthetic/{}/{}'.format(row['equipment_id'],row['metric']),json.dumps(row),qos=1)
        message.wait_for_publish(timeout=5)
        if not message.is_published():raise RuntimeError('MQTT publish timed out')
    def read(scenario):
        with psycopg.connect(dsn) as conn:
            return conn.execute('SELECT event_id,equipment_id,metric,value,unit,source_timestamp FROM industrial.measurements WHERE scenario_id=%s',(scenario,)).fetchall()
    try:
        publisher.connect('127.0.0.1',1883,60);publisher.loop_start()
        consumer=subprocess.Popen([sys.executable,'-B','-m','industrial_mvp.mqtt','consume','--client-id',client_id,'--ephemeral'],cwd=str(ROOT),env={**os.environ,'INDUSTRIAL_DSN':dsn},stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        probe=dict(records['normal'][0]);probe['scenario_id']='seed-probe-'+uuid.uuid4().hex
        deadline=time.monotonic()+10
        while not read(probe['scenario_id']) and time.monotonic()<deadline:
            if consumer.poll() is not None:raise RuntimeError('MQTT consumer failed')
            publish(probe);time.sleep(.1)
        if not read(probe['scenario_id']):raise RuntimeError('MQTT consumer did not become ready')
        for items in records.values():
            for item in items:publish(item)
        deadline=time.monotonic()+timeout
        for scenario,items in records.items():
            scenario_id='demo-v1-'+scenario
            while time.monotonic()<deadline:
                if consumer.poll() is not None:raise RuntimeError('MQTT consumer failed during ingestion')
                actual=read(scenario_id)
                if len(actual)>=len(items):break
                time.sleep(.1)
            expected={(x['event_id'],x['equipment_id'],x['metric'],float(x['value']),x['unit'],parse_time(x['source_timestamp'])) for x in items}
            if set(actual)!=expected:
                raise RuntimeError('Demo scenario {} incomplete or conflicts with existing data'.format(scenario_id))
        return {name:len(items) for name,items in records.items()}
    finally:
        if consumer is not None:
            consumer.terminate();consumer.wait(timeout=5)
        publisher.disconnect();publisher.loop_stop()

def main():
    counts=seed(os.environ.get('INDUSTRIAL_DSN','postgresql://industrial@127.0.0.1:5432/industrial'))
    print('Synthetic scenarios ready: '+', '.join('{}={}'.format(k,v) for k,v in counts.items()))
if __name__=='__main__':main()
