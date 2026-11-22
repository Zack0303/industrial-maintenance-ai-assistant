"""Reproducible local synthetic MQTT -> database -> MCP/graph scenario evaluation."""
import argparse
import asyncio
import json
import os
import subprocess
import sys
import time
import uuid
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from industrial_mvp.contracts import wire_record
from industrial_mvp.investigation_graph import run_graph
from simulator.industrial_m1 import generate

START='2026-01-01T00:00:00Z'; END='2026-01-01T00:00:12Z'
EXPECT={'normal':(None,0,0),'sustained':(None,1,0),'jump':('suspect_jump',0,0),
        'freeze':('suspect_frozen',0,0),'offline':(None,0,6),'insufficient':(None,0,10),
        'combined':('suspect_jump',1,0)}

def evaluate(dsn):
    import psycopg
    import paho.mqtt.client as mqtt
    run_id='eval-'+uuid.uuid4().hex[:12]
    cases={name:[] for name in EXPECT}
    for record in generate(42)['normalized']:
        if record['scenario_id'] in cases and record['equipment_id']=='P-101':
            data=wire_record(record)
            data['scenario_id']=run_id+'-'+record['scenario_id']
            cases[record['scenario_id']].append(data)
            if record['scenario_id']=='sustained':
                # Add one isolated earlier bad-looking sample while preserving the
                # six subsequent high-temperature samples and their evidence.
                combined=dict(data,scenario_id=run_id+'-combined')
                if combined['metric']=='bearing_temp' and combined['event_id'].endswith(':02'):
                    combined['value']=140.0
                cases['combined'].append(combined)
    publisher=mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    process=None
    def publish(record):
        info=publisher.publish('synthetic/{}/{}'.format(record['equipment_id'],record['metric']),json.dumps(record),qos=1)
        info.wait_for_publish(timeout=5)
        if not info.is_published():raise RuntimeError('broker publish timeout')
    def count(scenario):
        with psycopg.connect(dsn) as conn:
            return conn.execute('SELECT count(*) FROM industrial.measurements WHERE scenario_id=%s',(scenario,)).fetchone()[0]
    def wait_count(scenario,expected,timeout=15):
        deadline=time.monotonic()+timeout
        while time.monotonic()<deadline:
            if process.poll() is not None:raise RuntimeError('consumer exited')
            actual=count(scenario)
            if actual==expected:return
            if actual>expected:raise RuntimeError('unexpected event count')
            time.sleep(.1)
        raise RuntimeError('timed out waiting for consumer')
    try:
        publisher.connect('127.0.0.1',1883,60);publisher.loop_start()
        process=subprocess.Popen([sys.executable,'-B','-m','industrial_mvp.mqtt','consume'],cwd=str(ROOT),env={**os.environ,'INDUSTRIAL_DSN':dsn},stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        ready=dict(cases['normal'][0]);ready['scenario_id']=run_id+'-ready'
        # Repeat one id until consumer has established the persistent subscription.
        deadline=time.monotonic()+10
        while count(ready['scenario_id'])==0 and time.monotonic()<deadline:
            if process.poll() is not None:raise RuntimeError('consumer exited before subscription')
            publish(ready);time.sleep(.2)
        wait_count(ready['scenario_id'],1)
        for items in cases.values():
            for record in items: publish(record)
        for name,items in cases.items(): wait_count(run_id+'-'+name,len(items))
        outcomes=[]
        for name,items in cases.items():
            report=asyncio.run(run_graph(run_id+'-'+name,'P-101',START,END))
            kinds=sorted({f['type'] for f in report['quality_findings']})
            temp=next((v for v in report['data_quality'] if v['metric']=='bearing_temp'),{})
            actual={'quality':kinds,'hypotheses':len(report['hypotheses']),'missing':temp.get('missing_seconds')}
            kind,hypotheses,missing=EXPECT[name]
            expected={'quality':[kind] if kind else [],'hypotheses':hypotheses,'missing':missing}
            refs={r['event_id'] for r in report['evidence_records']}
            citations=all(set(f['evidence_ids']).issubset(refs) for f in report['quality_findings']) and all(set(h['supporting_evidence_ids']).issubset(refs) for h in report['hypotheses'])
            passed=(actual==expected and citations and report['review']['status']=='pending' and all(t['status']=='ok' for t in report['tool_trace']))
            outcomes.append({'name':name,'synthetic_inputs':items,'expected':expected,'actual':actual,'references_in_window':citations,'passed':passed,'report':report})
        return {'synthetic':True,'run_id':run_id,'seed':42,'purpose':'developer-authored regression, not industrial accuracy','cases':outcomes}
    finally:
        if process is not None:
            process.terminate();process.wait(timeout=5)
        publisher.disconnect();publisher.loop_stop()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,required=True)
    args=p.parse_args()
    dsn=os.environ.get('INDUSTRIAL_DSN','postgresql://industrial@127.0.0.1:5432/industrial')
    results=evaluate(dsn)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(results,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    for case in results['cases']:print('{}: {}'.format(case['name'],'PASS' if case['passed'] else 'FAIL'))
    print('Saved:',args.output)
    return 0 if all(c['passed'] for c in results['cases']) else 1
if __name__=='__main__': raise SystemExit(main())
