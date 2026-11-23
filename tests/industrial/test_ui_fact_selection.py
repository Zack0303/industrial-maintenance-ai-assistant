import json
import unittest
from pathlib import Path
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
try:
    from .test_ui_offline_workflow import fake_graph, FakeReviewService
except ImportError:
    from test_ui_offline_workflow import fake_graph, FakeReviewService

ROOT=Path(__file__).resolve().parents[2]
class Response:
    def __enter__(self):return self
    def __exit__(self,*args):pass
    def read(self,size):return json.dumps({'message':{'content':'{"selected_observation_ids":["OBS-001"]}'}}).encode()
class Opener:
    def open(self,request,timeout):return Response()
class FactSelectionUITests(unittest.TestCase):
    def test_local_selection_displays_original_evidence_and_preserves_gaps(self):
        with patch('industrial_mvp.investigation_graph.run_graph',fake_graph), patch('industrial_mvp.review.ReviewService',FakeReviewService), patch('industrial_mvp.narrative.urllib.request.build_opener',return_value=Opener()):
            app=AppTest.from_file(str(ROOT/'industrial_app.py'),default_timeout=20).run()
            next(b for b in app.button if b.label.startswith('开始调查')).click().run()
            next(s for s in app.selectbox if s.label.startswith('解读方式')).select('本地 Ollama（需自备模型）')
            next(b for b in app.button if b.label.startswith('生成解读')).click().run()
            self.assertFalse(app.exception)
            self.assertFalse(app.error)
            view=app.session_state['industrial_explanation']
            report=app.session_state['industrial_report']
            self.assertEqual(view['mode'],'report_fact_selection')
            self.assertEqual(view['selected_observations'][0]['text'],report['observations'][0]['text'])
            self.assertEqual(view['all_evidence_gaps'],report['gaps'])
            self.assertEqual(view['applicable_manuals'],report['document_evidence'])
            self.assertTrue(any('模型未选择' in w.value for w in app.warning))
            self.assertEqual(report['review']['status'],'pending')

    def test_unavailable_model_keeps_original_report_and_pending_review(self):
        from urllib.error import URLError
        class Down:
            def open(self,request,timeout):raise URLError('synthetic local service unavailable')
        with patch('industrial_mvp.investigation_graph.run_graph',fake_graph), patch('industrial_mvp.review.ReviewService',FakeReviewService), patch('industrial_mvp.narrative.urllib.request.build_opener',return_value=Down()):
            app=AppTest.from_file(str(ROOT/'industrial_app.py'),default_timeout=20).run()
            next(b for b in app.button if b.label.startswith('开始调查')).click().run()
            original=app.session_state['industrial_report']
            next(s for s in app.selectbox if s.label.startswith('解读方式')).select('本地 Ollama（需自备模型）')
            next(b for b in app.button if b.label.startswith('生成解读')).click().run()
            self.assertFalse(app.exception)
            self.assertTrue(any('解读不可用' in e.value for e in app.error))
            self.assertEqual(app.session_state['industrial_report'],original)
            self.assertEqual(app.session_state['industrial_report']['review']['status'],'pending')
            self.assertIsNone(app.session_state.get('industrial_review'))

    def test_second_failed_call_clears_previous_selection(self):
        from urllib.error import URLError
        class Down:
            def open(self,request,timeout): raise URLError('synthetic service unavailable')
        with patch('industrial_mvp.investigation_graph.run_graph',fake_graph), patch('industrial_mvp.review.ReviewService',FakeReviewService), patch('industrial_mvp.narrative.urllib.request.build_opener',side_effect=[Opener(),Down()]):
            app=AppTest.from_file(str(ROOT/'industrial_app.py'),default_timeout=20).run()
            next(b for b in app.button if b.label.startswith('开始调查')).click().run()
            next(s for s in app.selectbox if s.label.startswith('解读方式')).select('本地 Ollama（需自备模型）')
            next(b for b in app.button if b.label.startswith('生成解读')).click().run()
            self.assertIsNotNone(app.session_state.get('industrial_explanation'))
            original=app.session_state['industrial_report']
            next(b for b in app.button if b.label.startswith('生成解读')).click().run()
            self.assertTrue(any('解读不可用' in e.value for e in app.error))
            self.assertIsNone(app.session_state.get('industrial_explanation'))
            self.assertEqual(app.session_state['industrial_report'],original)
