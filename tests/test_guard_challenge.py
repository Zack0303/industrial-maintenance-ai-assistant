import unittest
from pathlib import Path

from evaluation.guard_challenge import evaluate_hints, summarize
from qa import Passage

DATA = Path(__file__).resolve().parents[1] / 'data'


class GuardChallengeTests(unittest.TestCase):
    def setUp(self):
        self.cases = [
            {'id': 'no-doc', 'language': 'en', 'question': 'pump', 'category': 'missing_fact',
             'expected_source': None, 'expected_text': None},
            {'id': 'wrong-id', 'language': 'en', 'question': 'pump P-999', 'category': 'wrong_equipment',
             'expected_source': None, 'expected_text': None},
            {'id': 'positive', 'language': 'en', 'question': 'pump P-101', 'category': 'direct',
             'expected_source': 'pump.txt', 'expected_text': 'vibration'},
        ]

    def test_no_doc_and_blocked_hint_are_distinct(self):
        def fake(question, directory, limit=3):
            if question == 'pump':
                return []
            if question == 'pump P-999':
                return [Passage('pump.txt', 'P-101 vibration', 1)]
            return [Passage('pump.txt', 'P-101 vibration', 1), Passage('motor.txt', 'M-202', 1)]
        rows = evaluate_hints(self.cases, DATA, fake)
        self.assertEqual(rows[0]['hint'], 'no_documents')
        self.assertFalse(rows[0]['blocked_by_hint'])
        self.assertEqual(rows[1]['hint'], 'equipment_mismatch')
        self.assertTrue(rows[1]['blocked_by_hint'])
        # The target paragraph is present, but a conflicting candidate blocks generation.
        self.assertTrue(rows[2]['expected_top3'])
        self.assertTrue(rows[2]['blocked_by_hint'])
        report = '\n'.join(summarize(rows))
        self.assertIn('unsupported=2 no-doc=1 hint-blocked-with-doc=1 unblocked-with-doc=0', report)
        self.assertIn('answerable=1 expected-in-top3=1 no-doc=0 hint-blocked-with-expected=1/1', report)

    def test_unblocked_unsupported_is_reported_separately(self):
        cases = [dict(self.cases[0], question='motor temperature')]
        def fake(*_args, **_kwargs):
            return [Passage('motor.txt', 'temperature increased', 1)]
        rows = evaluate_hints(cases, DATA, fake)
        self.assertEqual(rows[0]['hint'], 'unverified')
        self.assertIn('unblocked-with-doc=1', '\n'.join(summarize(rows)))


if __name__ == '__main__':
    unittest.main()
