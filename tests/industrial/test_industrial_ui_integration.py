"""Synthetic UI, MCP graph and review against a dedicated local database."""
import json
import os
import unittest
from pathlib import Path
from unittest.mock import patch
from industrial_mvp.contracts import wire_record
from simulator.industrial_m1 import generate

ROOT=Path(__file__).resolve().parents[2]
@unittest.skipUnless(os.getenv('INDUSTRIAL_TEST_DSN'),'requires dedicated synthetic TimescaleDB and review migration')
class IndustrialUIIntegration(unittest.TestCase):
    def test_review_and_task_through_streamlit(self):
        from industrial_mvp.store import PostgresStore
        from streamlit.testing.v1 import AppTest
        import psycopg
        dsn=os.environ['INDUSTRIAL_TEST_DSN']
        store=PostgresStore(dsn)
        try:
            for row in generate(42)['normalized']:
                if row['scenario_id']=='sustained' and row['equipment_id']=='P-101' and row['metric'] in ('bearing_temp','run_state'):
                    wire=wire_record(row)
                    self.assertIn(store.ingest(json.dumps(wire).encode(),'mqtt','synthetic/P-101/'+wire['metric'],row['received_at']), ('accepted','duplicate'))
        finally: store.close()
        with patch.dict(os.environ,{'INDUSTRIAL_DSN':dsn}):
            app=AppTest.from_file(str(ROOT/'industrial_app.py'),default_timeout=30).run()
            app.selectbox[0].select('sustained')
            next(b for b in app.button if b.label.startswith('开始调查')).click().run(timeout=30)
            self.assertEqual(len(app.exception),0)
            self.assertFalse(app.error)
            report=app.session_state['industrial_report']
            self.assertEqual(len(report['hypotheses']),1)
            self.assertEqual(len(report['evidence_records']),24)
            next(x for x in app.selectbox if x.label.startswith('决定')).select('accepted')
            next(x for x in app.button if x.label.startswith('确认复核')).click().run(timeout=30)
            self.assertEqual(len(app.exception),0)
            outcome=app.session_state['industrial_review']
            self.assertEqual(outcome['decision'],'accepted')
            self.assertIsNotNone(outcome['task_id'])
            next(x for x in app.text_area if x.label.startswith('模拟现场结果')).set_value('Synthetic test finding')
            next(x for x in app.button if x.label.startswith('完成模拟任务')).click().run(timeout=30)
            self.assertEqual(len(app.exception),0)
            with psycopg.connect(dsn) as conn:
                row=conn.execute('SELECT status,result FROM industrial.mock_tasks WHERE task_id=%s',(outcome['task_id'],)).fetchone()
                self.assertEqual(row,('completed','Synthetic test finding'))
