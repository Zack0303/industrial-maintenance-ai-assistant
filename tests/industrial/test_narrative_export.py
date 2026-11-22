import copy
import json
import unittest
from pathlib import Path
from unittest.mock import patch

from industrial_mvp.narrative import ExplanationError, explain_local, explain_mock
from industrial_mvp.report_export import export_snapshot

ROOT=Path(__file__).resolve().parents[2]

class ExplanationAndExportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        data=json.loads((ROOT/'evaluation/industrial/results/2026-11-19-history-seed42.json').read_text())
        cls.report=next(case['report'] for case in data['cases'] if case['name']=='sustained')
    def test_mock_explanation_is_separate_and_cited(self):
        original=copy.deepcopy(self.report)
        result=explain_mock(self.report)
        self.assertEqual(result['provider'],'offline_mock_not_llm')
        self.assertFalse(result['verified_semantics'])
        self.assertTrue(set(result['evidence_ids']).issubset({r['event_id'] for r in self.report['evidence_records']}))
        self.assertEqual(self.report,original)
    def test_no_evidence_or_unknown_ids_are_rejected(self):
        from industrial_mvp.narrative import validate_result
        no_evidence=copy.deepcopy(self.report);no_evidence['evidence_records']=[]
        with self.assertRaises(ExplanationError): explain_mock(no_evidence)
        with self.assertRaises(ExplanationError): validate_result({'explanation':'x','evidence_ids':['not-a-record'],'uncertainties':[]},{'known'})
        with self.assertRaises(ExplanationError): explain_local(self.report,'http://example.com')
    def test_local_provider_request_is_bounded_and_citations_checked(self):
        event=self.report['evidence_records'][0]['event_id']
        class Response:
            def __enter__(self): return self
            def __exit__(self,*args): pass
            def read(self,size):
                self.max_size=size
                return json.dumps({'message':{'content':json.dumps({'explanation':'unverified','evidence_ids':[event],'uncertainties':['review']})}}).encode()
        class Opener:
            def open(self,request,timeout):
                self.request=request;self.timeout=timeout;return Response()
        opener=Opener()
        with patch('industrial_mvp.narrative.urllib.request.build_opener',return_value=opener):
            answer=explain_local(self.report,'local-model:1',timeout=3)
        self.assertEqual(opener.request.full_url,'http://127.0.0.1:11434/api/chat')
        payload=json.loads(opener.request.data)
        schema=payload['format']
        self.assertEqual(set(schema['required']),{'explanation','evidence_ids','uncertainties'})
        self.assertIn(event,schema['properties']['evidence_ids']['items']['enum'])
        self.assertEqual(opener.timeout,3)
        self.assertEqual(answer['evidence_ids'],[event])
        self.assertFalse(answer['verified_semantics'])
    def test_snapshot_preserves_pending_and_separate_review(self):
        review={'identity':'simulated','decision':'modified','task_id':'task-1','reviewer':'demo','note':'alternative'}
        explanation=explain_mock(self.report)
        data=json.loads(export_snapshot(self.report,review,'Synthetic outcome',explanation))
        self.assertEqual(data['report_snapshot_at_generation']['review']['status'],'pending')
        self.assertEqual(data['review_recorded_in_this_session']['decision'],'modified')
        self.assertEqual(data['task_result_recorded_in_this_session'],'Synthetic outcome')
        self.assertFalse(data['optional_unverified_explanation_from_session']['verified_semantics'])
    def test_snapshot_rejects_impossible_task_state(self):
        with self.assertRaises(ValueError): export_snapshot(self.report,None,'outcome')
        with self.assertRaises(ValueError): export_snapshot(self.report,{'identity':'simulated','decision':'returned','task_id':'task'})
        with self.assertRaises(ValueError): export_snapshot(self.report,{'identity':'simulated','decision':'accepted','task_id':None})
