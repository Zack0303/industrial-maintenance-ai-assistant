"""Publish a short current-time three-pump MQTT alarm demonstration, synthetic only."""
import argparse
import json
import math
import os
import subprocess
import sys
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from industrial_mvp.monitor import SCENARIO
from industrial_mvp.store import PostgresStore

ROOT=Path(__file__).resolve().parents[1]
DEVICES=('P-101','P-102','P-103')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--duration',type=int,default=22,help='seconds, from 18 to 120')
    args=parser.parse_args()
    if not 18<=args.duration<=120: parser.error('duration must be between 18 and 120 seconds')
    import paho.mqtt.client as mqtt
    dsn=os.getenv('INDUSTRIAL_DSN','postgresql://industrial@127.0.0.1:5432/industrial')
    session=uuid.uuid4().hex[:12]
    client=mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    consumer=None;store=None
    def publish(row):
        message=client.publish('synthetic/{}/{}'.format(row['equipment_id'],row['metric']),json.dumps(row),qos=1)
        message.wait_for_publish(timeout=5)
        if not message.is_published(): raise RuntimeError('MQTT publish timed out')
    try:
        store=PostgresStore(dsn)
        client.connect('127.0.0.1',1883,60);client.loop_start()
        consumer=subprocess.Popen([sys.executable,'-B','-m','industrial_mvp.mqtt','consume',
                                   '--client-id','live-demo-'+session,'--ephemeral'],cwd=str(ROOT),
                                  env={**os.environ,'INDUSTRIAL_DSN':dsn},stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        probe_time=datetime.now(timezone.utc).replace(microsecond=0)
        probe={'schema_version':'1.0.0','synthetic':True,'scenario_id':'live-probe-'+session,
               'event_id':'probe-'+session,'equipment_id':'P-101','metric':'bearing_temp',
               'value':60.0,'unit':'degC','source_timestamp':probe_time.isoformat()}
        deadline=time.monotonic()+10
        while time.monotonic()<deadline:
            if consumer.poll() is not None:raise RuntimeError('synthetic MQTT consumer exited')
            publish(probe)
            a=(probe_time-timedelta(seconds=1)).isoformat();b=(probe_time+timedelta(seconds=2)).isoformat()
            if store.query(probe['scenario_id'],'P-101','bearing_temp',a,b)['records']:break
            time.sleep(.15)
        else:raise RuntimeError('synthetic MQTT consumer not ready')
        start=math.ceil(time.time())
        print('模拟数据开始：P-101 第 6–15 秒为虚构高温，随后恢复；共 {} 秒。'.format(args.duration),flush=True)
        for tick in range(args.duration):
            delay=start+tick-time.time()
            if delay>0:time.sleep(delay)
            stamp=datetime.fromtimestamp(start+tick,timezone.utc).isoformat()
            p101_temperature=None
            for equipment in DEVICES:
                high=equipment=='P-101' and 5<=tick<15
                values={'bearing_temp':(85 if high else 60)+(-.2,-.1,.1,.2)[tick%4],
                        'vibration_rms':2.0,'motor_current':10.0,'run_state':1}
                if equipment=='P-101': p101_temperature=values['bearing_temp']
                units={'bearing_temp':'degC','vibration_rms':'mm/s','motor_current':'A','run_state':'1'}
                for metric,value in values.items():
                    publish({'schema_version':'1.0.0','synthetic':True,'scenario_id':SCENARIO,
                             'event_id':'live:{}:{}:{}:{:03d}'.format(session,equipment,metric,tick),
                             'equipment_id':equipment,'metric':metric,'value':value,'unit':units[metric],
                             'source_timestamp':stamp})
            print('{} 秒：P-101 温度 {:.1f}°C（模拟）'.format(tick+1,p101_temperature),flush=True)
    finally:
        if consumer is not None:
            consumer.terminate()
            try:consumer.wait(timeout=5)
            except subprocess.TimeoutExpired:consumer.kill();consumer.wait(timeout=5)
        client.disconnect();client.loop_stop()
        if store is not None:store.close()
    print('模拟数据已停止；页面会在无新数据后提示数据不新鲜。',flush=True)

if __name__=='__main__':main()
