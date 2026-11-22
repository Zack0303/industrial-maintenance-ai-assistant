import copy
import unittest
from industrial_mvp.contracts import InvalidRecord, normalize, validate_window, wire_record
from industrial_mvp.mqtt import topic_for, topic_matches
from simulator.industrial_m1 import generate

class IngestionTests(unittest.TestCase):
    def setUp(self):
        self.fixture = generate(42)['normalized'][0]
        self.record = wire_record(self.fixture)
        self.received = '2026-01-01T00:00:01Z'

    def test_normalize_and_untrusted_flags(self):
        self.record['quality_flags'] = ['forged']
        result = normalize(self.record, 'mqtt', topic_for(self.record), self.received)
        self.assertEqual(result['quality_flags'], [])
        self.assertEqual(result['event_id'], self.fixture['event_id'])
        self.assertEqual(result['source_point'], 'synthetic/P-101/bearing_temp')
        self.assertTrue(topic_matches(topic_for(self.record), self.record))
        self.assertFalse(topic_matches('synthetic/P-102/bearing_temp', self.record))

    def test_invalid_records(self):
        for key, value in [('unit','F'),('equipment_id','P-999'),('metric','unknown'),('value',float('nan')),('value',True),('source_timestamp','2026-01-01'),('synthetic',False)]:
            bad = copy.copy(self.record); bad[key] = value
            with self.subTest(key=key,value=value), self.assertRaises(InvalidRecord):
                normalize(bad,'mqtt','topic',self.received)

    def test_time_quality(self):
        self.assertEqual(normalize(self.record,'mqtt','topic','2026-01-01T00:01:00Z')['quality_flags'],['stale'])
        self.assertEqual(normalize(self.record,'mqtt','topic','2025-12-31T23:59:50Z')['quality_flags'],['future_timestamp'])

    def test_query_validation(self):
        validate_window('P-101','bearing_temp','2026-01-01T00:00:00Z','2026-01-01T00:00:12Z',100)
        for args in [('P-999','bearing_temp','2026-01-01T00:00:00Z','2026-01-01T00:00:12Z',100),('P-101','bearing_temp','2026-01-01T00:00:12Z','2026-01-01T00:00:00Z',100),('P-101','bearing_temp','2026-01-01T00:00:00Z','2026-01-01T00:00:12Z',10001)]:
            with self.assertRaises(ValueError): validate_window(*args)

class QualityTests(unittest.TestCase):
    def test_missing_and_truncation(self):
        from industrial_mvp.quality import summarize
        q = {'window_start':'2026-01-01T00:00:00Z','window_end_exclusive':'2026-01-01T00:00:03Z','truncated':False,
             'records':[{'source_timestamp':'2026-01-01T00:00:00Z','quality_flags':[]}, {'source_timestamp':'2026-01-01T00:00:02Z','quality_flags':['stale']}]}
        summary = summarize(q)
        self.assertEqual((summary['expected_samples'],summary['missing_samples']), (3,1))
        self.assertEqual(summary['quality_flag_counts'], {'stale':1})
        q['truncated'] = True
        self.assertIsNone(summarize(q)['missing_samples'])
