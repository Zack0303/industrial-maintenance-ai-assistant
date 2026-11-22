"""Synthetic database + real MCP graph + UI with simulated local model response."""
import json
import os
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]

class Response:
    def __enter__(self): return self
    def __exit__(self,*args): pass
    def read(self,size):
        return json.dumps({'message':{'content':'{"selected_observation_ids":["OBS-001"]}'}}).encode()
class Opener:
    def open(self,request,timeout): return Response()

@unittest.skipUnless(os.getenv('INDUSTRIAL_TEST_DSN'),'requires dedicated synthetic TimescaleDB with seeded data')
class FactSelectionFullPath(unittest.TestCase):
    def test_explanation_does_not_create_review_or_task(self):
        import psycopg
        from streamlit.testing.v1 import AppTest
        from industrial_mvp.seed_demo import seed
        dsn=os.environ['INDUSTRIAL_TEST_DSN']
        seed(dsn)
        with patch.dict(os.environ,{'INDUSTRIAL_DSN':dsn}),patch('industrial_mvp.narrative.urllib.request.build_opener',return_value=Opener()):
            app=AppTest.from_file(str(ROOT/'industrial_app.py'),default_timeout=30).run()
            next(b for b in app.button if b.label.startswith('开始调查')).click().run(timeout=30)
            self.assertFalse(app.exception)
            report=app.session_state['industrial_report']
            self.assertEqual(report['scenario_id'],'demo-v1-sustained')
            next(s for s in app.selectbox if s.label.startswith('解读方式')).select('本地 Ollama（需自备模型）')
            next(b for b in app.button if b.label.startswith('生成解读')).click().run(timeout=30)
            self.assertFalse(app.exception)
            self.assertFalse(app.error)
            explanation=app.session_state['industrial_explanation']
            self.assertEqual(explanation['all_evidence_gaps'],report['gaps'])
            self.assertEqual(explanation['all_data_quality_findings'],report['quality_findings'])
            self.assertEqual(explanation['selected_observations'][0]['text'],report['observations'][0]['text'])
            with psycopg.connect(dsn) as conn:
                rows=conn.execute('SELECT review_status FROM industrial.investigations WHERE investigation_id=%s',(report['investigation_id'],)).fetchone()
                tasks=conn.execute('SELECT count(*) FROM industrial.mock_tasks WHERE investigation_id=%s',(report['investigation_id'],)).fetchone()[0]
            self.assertEqual(rows[0],'pending')
            self.assertEqual(tasks,0)
            next(s for s in app.selectbox if s.label.startswith('决定')).select('accepted')
            next(b for b in app.button if b.label.startswith('确认复核')).click().run(timeout=30)
            self.assertFalse(app.exception)
            outcome=app.session_state['industrial_review']
            self.assertEqual(outcome['decision'],'accepted')
            self.assertIsNotNone(outcome['task_id'])
            with psycopg.connect(dsn) as conn:
                tasks=conn.execute('SELECT count(*) FROM industrial.mock_tasks WHERE investigation_id=%s',(report['investigation_id'],)).fetchone()[0]
            self.assertEqual(tasks,1)
