import copy
import importlib.util
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('synthetic_ml_preview',ROOT/'evaluation/ml/preview.py')
preview=importlib.util.module_from_spec(spec)
spec.loader.exec_module(preview)

class MLPreviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base=ROOT/'evaluation/ml/fixtures'
        cls.demo=json.loads((base/'demo-p101-normal.json').read_text())
        cls.high=json.loads((base/'experiment-high-temperature.json').read_text())
    def test_out_of_range_abstains_and_retains_sources(self):
        out=preview.preview(self.demo)
        self.assertEqual(out['status'],'out_of_scope')
        self.assertIsNone(out['candidate'])
        self.assertEqual(len(out['evidence_records']),48)
        self.assertIn('source_point',out['evidence_records'][0])
    def test_missing_record_or_wrong_device_never_scores(self):
        for mode in ('missing','wrong_device','out_of_window','duplicate'):
            with self.subTest(mode=mode):
                value=copy.deepcopy(self.high)
                if mode=='missing': value['records'].pop()
                if mode=='wrong_device': value['records'][0]['equipment_id']='P-102' if value['equipment_id']!='P-102' else 'P-101'
                if mode=='out_of_window': value['records'][0]['source_timestamp']=value['window_end_exclusive']
                if mode=='duplicate': value['records'][0]['event_id']=value['records'][1]['event_id']
                out=preview.preview(value)
                self.assertEqual(out['status'],'invalid_or_unavailable')
                self.assertIsNone(out['candidate'])
    def test_quality_flag_abstains_before_loading_model(self):
        value=copy.deepcopy(self.high);value['records'][0]['quality_flags']=['bad_source_quality']
        with patch.dict(sys.modules,{'joblib':None}):
            out=preview.preview(value)
        self.assertEqual(out['status'],'not_evaluable')
        self.assertIn('data_quality_flags',out['reasons'])
        self.assertIsNone(out['channel_scores'])
