"""The evaluation checks omissions and copied evidence, without calling a model."""
import copy
import importlib.util
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'evaluation/industrial'))
spec=importlib.util.spec_from_file_location('local_model_evaluation',ROOT/'evaluation/industrial/local_model_evaluation.py')
evaluation=importlib.util.module_from_spec(spec);spec.loader.exec_module(evaluation)
from industrial_mvp.narrative import selected_report_view, ExplanationError

class EvaluationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        data=json.loads((ROOT/'evaluation/industrial/results/2026-11-21-final-scenarios.json').read_text())
        cls.case=next(c for c in data['cases'] if c['name']=='sustained')
    def test_success_reports_omissions_and_preserves_evidence(self):
        case=copy.deepcopy(self.case)
        def mock_call(report,model,timeout):
            return selected_report_view(report,['OBS-001'],'synthetic-test',model)
        outcome=evaluation.assess_case(case,'test-model',mock_call)
        self.assertEqual(outcome['status'],'selected')
        self.assertEqual(outcome['omitted_observations'],len(case['report']['observations'])-1)
        self.assertTrue(outcome['report_unchanged'])
        self.assertTrue(outcome['source_text_and_refs_copied'])
        self.assertTrue(outcome['mandatory_fields_preserved'])
    def test_failure_is_recorded_and_report_remains_intact(self):
        def unavailable(report,model,timeout):raise ExplanationError('synthetic service unavailable')
        outcome=evaluation.assess_case(copy.deepcopy(self.case),'test-model',unavailable)
        self.assertEqual(outcome['status'],'unavailable')
        self.assertTrue(outcome['report_unchanged'])
        self.assertIsNone(outcome['selected_view'])
