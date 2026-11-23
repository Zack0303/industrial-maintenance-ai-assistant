"""Local model chooses IDs only; displayed facts and gaps come from report."""
import copy
import json
import unittest
from pathlib import Path
from unittest.mock import patch
from industrial_mvp.narrative import ExplanationError, observation_catalog, selected_report_view, select_observations_local

ROOT=Path(__file__).resolve().parents[2]

class FactSelectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cases=json.loads((ROOT/'evaluation/industrial/results/2026-11-19-history-seed42.json').read_text())['cases']
        cls.report=next(c['report'] for c in cases if c['name']=='sustained')
    def test_selection_copies_only_existing_facts_and_preserves_all_gaps(self):
        original=copy.deepcopy(self.report)
        view=selected_report_view(self.report,['OBS-001'],'local_ollama','test')
        self.assertEqual(view['selected_observations'][0]['text'],self.report['observations'][0]['text'])
        self.assertEqual(view['selected_observations'][0]['evidence_ids'],self.report['observations'][0]['evidence_ids'])
        self.assertEqual(view['all_evidence_gaps'],self.report['gaps'])
        self.assertEqual(view['applicable_manuals'],self.report['document_evidence'])
        self.assertEqual(view['all_unverified_hypotheses'],self.report['hypotheses'])
        self.assertGreater(view['unselected_observation_count'],0)
        self.assertFalse(view['verified_semantics'])
        self.assertEqual(self.report,original)
    def test_unknown_duplicate_and_empty_selections_rejected(self):
        for selection in ([],['OBS-999'],['OBS-001','OBS-001'],['invented']):
            with self.subTest(selection=selection), self.assertRaises(ExplanationError):
                selected_report_view(self.report,selection,'local_ollama')
    def test_observation_with_unknown_record_is_rejected(self):
        report=copy.deepcopy(self.report);report['observations'][0]['evidence_ids']=['invented']
        with self.assertRaises(ExplanationError): observation_catalog(report)
    def test_local_model_cannot_add_new_text(self):
        class Response:
            def __init__(self,value): self.value=value
            def __enter__(self):return self
            def __exit__(self,*args):pass
            def read(self,size):return json.dumps({'message':{'content':json.dumps(self.value)}}).encode()
        class Opener:
            def __init__(self,value):self.value=value
            def open(self,request,timeout): self.request=request;return Response(self.value)
        opener=Opener({'selected_observation_ids':['OBS-001']})
        with patch('industrial_mvp.narrative.urllib.request.build_opener',return_value=opener):
            out=select_observations_local(self.report,'local-model:1')
        payload=json.loads(opener.request.data)
        self.assertEqual(opener.request.full_url,'http://127.0.0.1:11434/api/chat')
        self.assertEqual(set(payload['format']['properties']),{'selected_observation_ids'})
        self.assertEqual(out['selected_observations'][0]['text'],self.report['observations'][0]['text'])
        opener=Opener({'selected_observation_ids':['OBS-001'],'extra_fact':'invented'})
        with patch('industrial_mvp.narrative.urllib.request.build_opener',return_value=opener):
            with self.assertRaises(ExplanationError):select_observations_local(self.report,'local-model:1')

    def test_conflict_and_missing_manual_are_preserved(self):
        report=copy.deepcopy(self.report)
        report['document_evidence']=[]
        report['hypotheses']=[]
        report['gaps'].extend(['Synthetic manual lookup failed','Rule-analysis tool disagreed with selected evidence'])
        view=selected_report_view(report,['OBS-001'],'local_ollama','test')
        self.assertEqual(view['applicable_manuals'],[])
        self.assertEqual(view['all_unverified_hypotheses'],[])
        self.assertEqual(view['all_evidence_gaps'],report['gaps'])
