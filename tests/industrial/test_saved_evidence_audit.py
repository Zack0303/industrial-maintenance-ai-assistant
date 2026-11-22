import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('evidence_audit', ROOT / 'evaluation/industrial/check_evidence.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

class EvidenceAuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = json.loads((ROOT / 'evaluation/industrial/results/2026-11-19-history-seed42.json').read_text())['cases']
        cls.manuals = json.loads((ROOT / 'fixtures/industrial/manuals.json').read_text())['documents']
    def test_saved_synthetic_cases(self):
        for case in self.cases:
            with self.subTest(case=case['name']):
                self.assertEqual(module.check_case(case, self.manuals), [])
    def test_changed_evidence_and_manual_are_rejected(self):
        for kind in ('value', 'time', 'device', 'manual', 'reference', 'observation'):
            with self.subTest(kind=kind):
                case = copy.deepcopy(self.cases[1]); report = case['report']
                if kind == 'value': report['evidence_records'][0]['value'] = 12345
                if kind == 'time': report['evidence_records'][0]['source_timestamp'] = '2026-01-01T00:00:12Z'
                if kind == 'device': case['synthetic_inputs'][0]['equipment_id'] = 'P-102'
                if kind == 'manual': report['document_evidence'][0]['model'] = 'SYN-P200'
                if kind == 'observation': report['observations'][0]['text'] = 'wrong numeric range'
                if kind == 'reference': report['hypotheses'][0]['supporting_evidence_ids'][0] = 'missing-event'
                self.assertTrue(module.check_case(case, self.manuals))
    def test_hypothesis_support_is_checked_even_when_input_and_report_match(self):
        case = copy.deepcopy(self.cases[1]); report = case['report']
        event = report['hypotheses'][0]['supporting_evidence_ids'][0]
        next(x for x in case['synthetic_inputs'] if x['event_id'] == event)['value'] = 70
        next(x for x in report['evidence_records'] if x['event_id'] == event)['value'] = 70
        self.assertTrue(any('hypothesis unsupported' in e for e in module.check_case(case, self.manuals)))
