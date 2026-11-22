"""UI transitions with a synthetic saved report and in-memory services; no DB."""
import copy
import json
import unittest
from pathlib import Path
from unittest.mock import patch
from streamlit.testing.v1 import AppTest

ROOT=Path(__file__).resolve().parents[2]
DATA=json.loads((ROOT/'evaluation/industrial/results/2026-11-19-history-seed42.json').read_text())
REPORT=next(case['report'] for case in DATA['cases'] if case['name']=='sustained')

async def fake_graph(*args,**kwargs):
    return copy.deepcopy(REPORT)

class FakeReviewService:
    def __init__(self,dsn): pass
    def close(self): pass
    def save_report(self,report): return report['investigation_id']
    def decide(self,report_id,request_key,decision,reviewer,note=''):
        if decision=='modified' and not note.strip(): raise ValueError('modified decision requires a note')
        return {'decision':decision,'task_id':None if decision=='returned' else 'synthetic-task',
                'identity':'simulated','idempotent_replay':False}
    def complete_task(self,task_id,result):
        if not result.strip(): raise ValueError('result required')
        return {'task_id':task_id,'status':'completed','synthetic':True}

class OfflineUIWorkflowTests(unittest.TestCase):
    def test_accept_modify_return_and_mock_explanation(self):
        with patch('industrial_mvp.investigation_graph.run_graph',fake_graph), patch('industrial_mvp.review.ReviewService',FakeReviewService):
            for decision in ('accepted','modified','returned'):
                with self.subTest(decision=decision):
                    app=AppTest.from_file(str(ROOT/'industrial_app.py'),default_timeout=20).run()
                    next(b for b in app.button if b.label.startswith('开始调查')).click().run()
                    self.assertFalse(app.exception)
                    self.assertIn('industrial_report',app.session_state)
                    self.assertEqual(len(app.get('download_button')),1)
                    next(b for b in app.button if b.label.startswith('生成解读')).click().run()
                    self.assertFalse(app.exception)
                    self.assertEqual(app.session_state['industrial_explanation']['provider'],'offline_mock_not_llm')
                    next(s for s in app.selectbox if s.label.startswith('决定')).select(decision)
                    if decision=='modified':
                        next(t for t in app.text_area if t.label.startswith('说明')).set_value('Synthetic alternative')
                    next(b for b in app.button if b.label.startswith('确认复核')).click().run()
                    self.assertFalse(app.exception)
                    outcome=app.session_state['industrial_review']
                    self.assertEqual(outcome['decision'],decision)
                    self.assertEqual(outcome['task_id'] is None,decision=='returned')
                    if decision!='returned':
                        next(t for t in app.text_area if t.label.startswith('模拟现场结果')).set_value('Synthetic outcome')
                        next(b for b in app.button if b.label.startswith('完成模拟任务')).click().run()
                        self.assertFalse(app.exception)
                        self.assertEqual(app.session_state['industrial_task_result'],'Synthetic outcome')
