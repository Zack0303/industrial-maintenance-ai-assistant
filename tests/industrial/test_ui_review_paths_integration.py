"""Actual local database, MCP and Streamlit review paths with synthetic data."""
import json
import os
import unittest
from pathlib import Path
from unittest.mock import patch
from industrial_mvp.contracts import wire_record
from simulator.industrial_m1 import generate

ROOT=Path(__file__).resolve().parents[2]

@unittest.skipUnless(os.getenv('INDUSTRIAL_TEST_DSN'),'requires dedicated synthetic TimescaleDB')
class UIReviewPathsIntegration(unittest.TestCase):
    def test_modify_and_return_against_database(self):
        import psycopg
        from industrial_mvp.store import PostgresStore
        from streamlit.testing.v1 import AppTest
        dsn=os.environ['INDUSTRIAL_TEST_DSN']
        store=PostgresStore(dsn)
        try:
            for row in generate(42)['normalized']:
                if row['scenario_id']=='sustained' and row['equipment_id']=='P-101' and row['metric'] in ('bearing_temp','run_state'):
                    record=wire_record(row)
                    self.assertIn(store.ingest(json.dumps(record).encode(),'mqtt','synthetic/P-101/'+record['metric'],row['received_at']),('accepted','duplicate'))
        finally: store.close()
        with patch.dict(os.environ,{'INDUSTRIAL_DSN':dsn}):
            for decision in ('modified','returned'):
                with self.subTest(decision=decision):
                    app=AppTest.from_file(str(ROOT/'industrial_app.py'),default_timeout=30).run()
                    app.selectbox[0].select('sustained')
                    next(b for b in app.button if b.label.startswith('开始调查')).click().run(timeout=30)
                    self.assertFalse(app.exception)
                    report=app.session_state['industrial_report']
                    next(s for s in app.selectbox if s.label.startswith('决定')).select(decision)
                    if decision=='modified':
                        next(b for b in app.button if b.label.startswith('确认复核')).click().run(timeout=30)
                        self.assertTrue(app.error)
                        self.assertIsNone(app.session_state.get('industrial_review'))
                        next(t for t in app.text_area if t.label.startswith('说明')).set_value('Synthetic alternative')
                    next(b for b in app.button if b.label.startswith('确认复核')).click().run(timeout=30)
                    self.assertFalse(app.exception)
                    outcome=app.session_state['industrial_review']
                    self.assertEqual(outcome['decision'],decision)
                    self.assertEqual(outcome['task_id'] is None,decision=='returned')
                    with psycopg.connect(dsn) as conn:
                        review=conn.execute('SELECT decision,reviewer,note FROM industrial.reviews WHERE investigation_id=%s',(report['investigation_id'],)).fetchone()
                        count=conn.execute('SELECT count(*) FROM industrial.mock_tasks WHERE investigation_id=%s',(report['investigation_id'],)).fetchone()[0]
                    self.assertEqual(review[0],decision)
                    self.assertEqual(count,0 if decision=='returned' else 1)
                    if decision=='modified':
                        self.assertEqual(review[2],'Synthetic alternative')
                        next(t for t in app.text_area if t.label.startswith('模拟现场结果')).set_value('Synthetic follow-up')
                        next(b for b in app.button if b.label.startswith('完成模拟任务')).click().run(timeout=30)
                        self.assertFalse(app.exception)
                        with psycopg.connect(dsn) as conn:
                            task=conn.execute('SELECT status,result FROM industrial.mock_tasks WHERE task_id=%s',(outcome['task_id'],)).fetchone()
                        self.assertEqual(task,('completed','Synthetic follow-up'))
