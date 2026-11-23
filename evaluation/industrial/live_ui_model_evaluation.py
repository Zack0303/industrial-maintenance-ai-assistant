"""Exercise actual synthetic live alert -> Streamlit -> local model -> mock review."""
import json
import os
import subprocess
import sys
import time
import tempfile
import psycopg
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from industrial_mvp.alarm_service import AlarmService
from streamlit.testing.v1 import AppTest


def main():
    dsn=os.environ.get('INDUSTRIAL_DSN');model=os.environ.get('INDUSTRIAL_LOCAL_MODEL')
    if not dsn or not model:raise ValueError('dedicated synthetic DSN and installed local model required')
    out=Path(sys.argv[1]); service=AlarmService(dsn); before={r['alarm_id'] for r in service.list_alarms()}
    worker=publisher=None
    publisher_log=tempfile.TemporaryFile(mode="w+t")
    worker_log=tempfile.TemporaryFile(mode="w+t")
    try:
        worker=subprocess.Popen([sys.executable,'-B','-m','industrial_mvp.alarm_worker'],cwd=str(ROOT),stdout=worker_log,stderr=worker_log)
        publisher=subprocess.Popen([sys.executable,'-B','-m','simulator.live_alarm_demo'],cwd=str(ROOT),stdout=publisher_log,stderr=publisher_log)
        target=None;deadline=time.monotonic()+40
        while time.monotonic()<deadline:
            rows=[r for r in service.list_alarms() if r['alarm_id'] not in before and r['equipment_id']=='P-101']
            if rows and rows[0]['condition_status']=='recovered' and publisher.poll() is not None:
                target=rows[0];break
            time.sleep(.3)
        if target is None or publisher.wait(timeout=5)!=0:raise RuntimeError('live synthetic alarm did not recover; publisher status {} (see temporary log)'.format(publisher.poll()))
        app=AppTest.from_file(str(ROOT/'industrial_app.py'),default_timeout=45).run()
        if app.exception:raise RuntimeError('UI failed on initial load')
        button=next(b for b in app.button if b.key=='investigate-alarm-{}'.format(target['alarm_id']))
        button.click().run(timeout=45)
        if app.exception:raise RuntimeError('UI failed to open investigation')
        report=app.session_state['industrial_report']
        if report['equipment_id']!=target['equipment_id'] or report['scenario_id']!=target['scenario_id']:
            raise RuntimeError('investigation does not match alarm')
        if report['review']['status']!='pending' or not report['hypotheses']:raise RuntimeError('unexpected report status')
        alarm_ids={item['event_id'] for item in target['evidence']}
        report_ids={item['event_id'] for item in report['evidence_records']}
        if not alarm_ids.issubset(report_ids) or not report['document_evidence']:
            raise RuntimeError('alarm evidence or matching manual is missing')
        with psycopg.connect(dsn) as conn:
            count_before=conn.execute('SELECT count(*) FROM industrial.mock_tasks WHERE investigation_id=%s',(report['investigation_id'],)).fetchone()[0]
        if count_before:raise RuntimeError('task already exists before human review')
        next(x for x in app.selectbox if x.label.startswith('解读方式')).select('本地 Ollama（需自备模型）')
        next(x for x in app.text_input if x.label.startswith('本地模型名称')).set_value(model)
        next(x for x in app.button if x.label.startswith('生成解读')).click().run(timeout=45)
        if app.exception:raise RuntimeError('UI failed while requesting model')
        explanation=app.session_state['industrial_explanation']
        if explanation['model']!=model or explanation['provider']!='local_ollama':raise RuntimeError('wrong model output')
        if explanation['all_evidence_gaps']!=report['gaps'] or explanation['all_data_quality_findings']!=report['quality_findings']:
            raise RuntimeError('model view dropped mandatory report evidence')
        with psycopg.connect(dsn) as conn:
            count_after_model=conn.execute('SELECT count(*) FROM industrial.mock_tasks WHERE investigation_id=%s',(report['investigation_id'],)).fetchone()[0]
        if count_after_model:raise RuntimeError('model created a task before human review')
        # Explicitly perform a simulated review through the actual UI.
        next(x for x in app.selectbox if x.label.startswith('决定')).select('accepted')
        next(x for x in app.button if x.label.startswith('确认复核')).click().run(timeout=45)
        if app.exception:raise RuntimeError('UI failed during simulated review')
        review=app.session_state['industrial_review']
        if review['decision']!='accepted' or not review['task_id']:raise RuntimeError('mock review did not create a task')
        result={'synthetic':True,'alarm_id':target['alarm_id'],'alarm_equipment':target['equipment_id'],
                'alarm_recovered':True,'investigation_id':report['investigation_id'],'investigation_equipment':report['equipment_id'],
                'scenario_id':report['scenario_id'],'window_start':report['window_start'],'window_end_exclusive':report['window_end_exclusive'],
                'alarm_evidence_ids':[e['event_id'] for e in target['evidence']],
                'report_evidence_ids':[e['event_id'] for e in report['evidence_records']],
                'manuals':report['document_evidence'],'model':model,'model_result':explanation,
                'tasks_before_model':count_before,'tasks_after_model':count_after_model,
                'review_decision':review['decision'],'synthetic_task_id':review['task_id'],
                'note':'Synthetic data and scripted simulated review; not an actual human decision or industrial diagnosis.'}
        out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
        print('PASS: live MQTT → saved/recovered alarm → UI investigation → real local model → simulated UI review and task')
    finally:
        for proc in (publisher,worker):
            if proc and proc.poll() is None:
                proc.terminate()
                try:proc.wait(timeout=5)
                except subprocess.TimeoutExpired:proc.kill();proc.wait(timeout=5)
        service.close()
        publisher_log.close();worker_log.close()
if __name__=='__main__':main()
