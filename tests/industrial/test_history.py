"""History window, provenance, and no future leakage in synthetic work orders."""
import unittest
from industrial_mvp.history import search_history

class SyntheticHistoryTests(unittest.TestCase):
    def test_known_record_and_legacy_provenance(self):
        result=search_history('P-101','2026-01-01T00:00:00Z')
        self.assertEqual(result['status'],'ok')
        self.assertEqual(len(result['records']),1)
        record=result['records'][0]
        self.assertEqual((record['id'],record['equipment_id']),('WO-DEMO-001','P-101'))
        self.assertTrue(record['synthetic'])
        self.assertEqual(record['timestamp_basis'],'synthetic_fixture')
        self.assertEqual(record['source'],'synthetic mock work orders')
        self.assertEqual(record['observed_at'],'2025-12-20T10:00:00Z')
    def test_empty_and_window_filter_are_distinct(self):
        self.assertEqual(search_history('P-102','2026-01-01T00:00:00Z')['status'],'no_records')
        before='2025-12-20T10:00:00Z'
        result=search_history('P-101',before)
        self.assertEqual(result['status'],'no_relevant_records')
        self.assertEqual(result['records'],[])
        self.assertEqual(search_history('P-101','2026-03-01T00:00:00Z')['status'],'no_relevant_records')
    def test_invalid_bounds_and_equipment_rejected(self):
        for args in [('P-999','2026-01-01T00:00:00Z',30,5),('P-101','2026-01-01',30,5),('P-101','2026-01-01T00:00:00Z',91,5),('P-101','2026-01-01T00:00:00Z',30,6)]:
            with self.subTest(args=args), self.assertRaises(ValueError):search_history(*args)
