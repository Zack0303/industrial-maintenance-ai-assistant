"""Offline checks of synthetic M1 examples, not an industrial accuracy test."""
import json
import sys
import unittest
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from simulator.industrial_m1 import generate, REGISTRY

F = ROOT / 'fixtures/industrial'
def read(name):
    return json.loads((F / name).read_text(encoding='utf-8'))

def time(value):
    return datetime.fromisoformat(value.replace('Z', '+00:00'))

class M1Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = read('generated-seed42.json')
        cls.records = cls.data['normalized']

    def test_reproducible_and_registry(self):
        self.assertEqual(self.data, generate(42))
        devices = REGISTRY['devices']
        self.assertEqual(len(devices), 3)
        self.assertEqual(len({d['equipment_id'] for d in devices}), 3)
        self.assertEqual(len({d['alias'] for d in devices}), 3)
        docs = {d['document_id']: d for d in read('manuals.json')['documents']}
        for d in devices:
            self.assertEqual(set(d['points']), set(REGISTRY['points']))
            self.assertEqual(docs[d['manual_id']]['model'], d['model'])

    def test_raw_lineage_and_units(self):
        raw = {(r['scenario_id'], r['event_id']): r for r in self.data['raw']}
        self.assertEqual(len(raw), len(self.data['raw']))
        self.assertEqual(len(raw), len(self.records))
        for n in self.records:
            r = raw[(n['scenario_id'], n['event_id'])]
            for key in ('source','source_point','source_timestamp','received_at','schema_version','synthetic'):
                self.assertEqual(n[key], r[key])
            self.assertEqual(n['value'], r['payload']['value'])
            self.assertEqual(n['unit'], r['payload']['unit'])
            self.assertEqual(n['unit'], REGISTRY['points'][n['metric']]['unit'])
            self.assertGreaterEqual(time(n['received_at']), time(n['source_timestamp']))
            self.assertEqual(n['transform_version'], 'identity-1.0')

    def test_scenario_evidence(self):
        expected = {'normal':12,'sustained':12,'jump':12,'freeze':12,'offline':6,'insufficient':2}
        for scenario, count in expected.items():
            rows = [r for r in self.records if r['scenario_id'] == scenario and r['equipment_id'] == 'P-101' and r['metric'] == 'bearing_temp']
            self.assertEqual(len(rows), count)
            if scenario == 'sustained': self.assertEqual([r['value'] for r in rows[6:]], [85.0]*6)
            if scenario == 'jump': self.assertEqual(rows[6]['quality_flags'], ['suspect_jump'])
            if scenario == 'freeze':
                self.assertEqual([r['value'] for r in rows[4:]], [60.0]*8)
                self.assertEqual(rows[-1]['quality_flags'], ['suspect_frozen'])
        for scenario, count in [('offline',6),('insufficient',2)]:
            self.assertEqual(len([r for r in self.records if r['scenario_id'] == scenario and r['equipment_id'] == 'P-101']), count*4)

    def test_report_references_and_model(self):
        report = read('report-example.json')
        rows = {r['event_id']:r for r in self.records if r['scenario_id'] == report['scenario_id']}
        ids = [i for o in report['observations'] for i in o['evidence_ids']]
        ids += [i for h in report['hypotheses'] for key in ('supporting_evidence_ids','contradicting_evidence_ids') for i in h[key]]
        self.assertTrue(ids)
        for i in ids:
            r = rows[i]
            self.assertEqual(r['equipment_id'], report['equipment_id'])
            self.assertLessEqual(time(report['window_start']), time(r['source_timestamp']))
            self.assertLess(time(r['source_timestamp']), time(report['window_end_exclusive']))
        device = next(d for d in REGISTRY['devices'] if d['equipment_id'] == report['equipment_id'])
        docs = {d['document_id']:d for d in read('manuals.json')['documents']}
        for ref in report['document_evidence']:
            doc = docs[ref['document_id']]
            self.assertEqual(ref['document_id'], device['manual_id'])
            self.assertEqual((doc['model'],doc['version']), (device['model'],ref['version']))
            self.assertEqual(ref['model'], device['model'])
            self.assertIn(ref['section_id'], [s['section_id'] for s in doc['sections']])
        self.assertEqual(report['review']['status'], 'pending')

if __name__ == '__main__': unittest.main()
