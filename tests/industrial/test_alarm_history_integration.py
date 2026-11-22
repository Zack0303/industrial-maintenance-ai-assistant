"""Dedicated synthetic services: background monitor, persisted episode and investigation."""
import asyncio
import os
import subprocess
import sys
import time
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
@unittest.skipUnless(os.getenv('INDUSTRIAL_TEST_DSN') and os.getenv('INDUSTRIAL_TEST_MQTT')=='1','requires dedicated synthetic MQTT and TimescaleDB with alarm migration')
class AlarmHistoryIntegration(unittest.TestCase):
    def test_missing_data_does_not_recover_and_repeated_trigger_is_one_event(self):
        from datetime import datetime, timedelta, timezone
        from industrial_mvp.alarm_service import AlarmService
        from industrial_mvp.monitor import SCENARIO, RULE_VERSION
        service=AlarmService(os.environ['INDUSTRIAL_TEST_DSN'])
        now=datetime.now(timezone.utc).replace(microsecond=0)
        item={'scenario_id':SCENARIO,'rule_version':RULE_VERSION,'equipment_id':'P-103',
              'status':'active','reason':'high','evaluated_at':now.isoformat(),
              'window_start':(now-timedelta(seconds=5)).isoformat(),'window_end_exclusive':(now+timedelta(seconds=1)).isoformat(),
              'evidence_records':[{'event_id':'synthetic-evidence'}],'quality_findings':[]}
        try:
            service.record(item);service.record(item)
            active=[x for x in service.list_alarms() if x['equipment_id']=='P-103' and x['condition_status']=='active']
            self.assertEqual(len(active),1)
            service.record({**item,'status':'insufficient','reason':'missing'})
            self.assertEqual(next(x for x in service.list_alarms() if x['alarm_id']==active[0]['alarm_id'])['condition_status'],'active')
            service.record({**item,'status':'no_alarm','reason':'threshold_not_met'})
            recovered=next(x for x in service.list_alarms() if x['alarm_id']==active[0]['alarm_id'])
            self.assertEqual(recovered['condition_status'],'recovered')
            self.assertEqual(recovered['review_status'],'pending')
        finally:
            service.close()

    def test_background_episode_review_and_investigation(self):
        from industrial_mvp.alarm_service import AlarmService
        from industrial_mvp.investigation_graph import run_graph
        dsn=os.environ['INDUSTRIAL_TEST_DSN']; env={**os.environ,'INDUSTRIAL_DSN':dsn}
        service=AlarmService(dsn)
        before={x['alarm_id'] for x in service.list_alarms()}
        worker=subprocess.Popen([sys.executable,'-B','-m','industrial_mvp.alarm_worker'],cwd=str(ROOT),env=env,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,text=True)
        publisher=subprocess.Popen([sys.executable,'-B','-m','simulator.live_alarm_demo'],cwd=str(ROOT),env=env,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,text=True)
        try:
            seen=[];deadline=time.monotonic()+38;chosen=None
            while time.monotonic()<deadline:
                found=[x for x in service.list_alarms() if x['alarm_id'] not in before and x['equipment_id']=='P-101']
                if found:
                    chosen=found[0];seen.append(chosen['condition_status'])
                    if chosen['condition_status']=='recovered' and publisher.poll() is not None:break
                time.sleep(.3)
            self.assertEqual(publisher.wait(timeout=5),0,publisher.stderr.read())
            self.assertIn('active',seen,seen);self.assertIn('recovered',seen,seen)
            self.assertEqual(chosen['review_status'],'pending')
            self.assertTrue(chosen['evidence']);self.assertIsNotNone(chosen['recovered_at'])
            self.assertTrue(service.acknowledge(chosen['alarm_id'],'synthetic-reviewer'))
            self.assertFalse(service.acknowledge(chosen['alarm_id'],'synthetic-reviewer'))
            with patch.dict(os.environ,{'INDUSTRIAL_DSN':dsn}):
                report=asyncio.run(run_graph(chosen['scenario_id'],chosen['equipment_id'],chosen['window_start'].isoformat(),chosen['window_end_exclusive'].isoformat()))
            self.assertEqual(report['equipment_id'],'P-101')
            self.assertEqual(report['scenario_id'],'live-alarm-v1')
            self.assertTrue(report['hypotheses'],report['gaps'])
            evidence_ids={r['event_id'] for r in chosen['evidence']}
            self.assertTrue(evidence_ids.issubset({r['event_id'] for r in report['evidence_records']}))
            self.assertTrue(report['document_evidence'])
            time.sleep(4)
            self.assertEqual(next(x for x in service.list_alarms() if x['alarm_id']==chosen['alarm_id'])['condition_status'],'recovered')
        finally:
            for process in (publisher,worker):
                if process.poll() is None:
                    process.terminate()
                    try:process.wait(timeout=5)
                    except subprocess.TimeoutExpired:process.kill();process.wait(timeout=5)
                if process.stderr:process.stderr.close()
            service.close()
