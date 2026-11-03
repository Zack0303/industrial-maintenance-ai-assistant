import json
import tempfile
import unittest
from pathlib import Path
from evaluation.challenge import load_cases, summarize
from evaluation.run import evaluate

ROOT = Path(__file__).resolve().parents[1]


class ChallengeTests(unittest.TestCase):
    def test_frozen_labels_have_unique_paragraphs_and_balanced_cases(self):
        cases = load_cases(ROOT / 'evaluation/challenge_cases.json', ROOT / 'data')
        self.assertEqual(len(cases), 24)
        for lang in ('en', 'zh'):
            subset = [c for c in cases if c['language'] == lang]
            self.assertEqual(sum(c['expected_source'] is None for c in subset), 6)
            self.assertEqual(sum(c['expected_source'] is not None for c in subset), 6)

    def test_invalid_expected_anchor_rejected(self):
        bad = [{'id': 'bad', 'language': 'en', 'question': 'test', 'category': 'direct',
                'expected_source': 'pump.txt', 'expected_text': 'not a real anchor'}]
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'cases.json'
            path.write_text(json.dumps(bad), encoding='utf-8')
            with self.assertRaises(ValueError):
                load_cases(path, ROOT / 'data')

    def test_summary_distinguishes_positive_hit_and_unsupported_no_result(self):
        cases = [
            {'id': '1', 'language': 'en', 'category': 'direct', 'question': 'vibration',
             'expected_source': 'pump.txt', 'expected_text': 'unusual vibration and noise'},
            {'id': '2', 'language': 'en', 'category': 'missing_fact', 'question': 'pump maintenance interval',
             'expected_source': None, 'expected_text': None},
        ]
        report = '\n'.join(summarize(evaluate(cases, ROOT / 'data')))
        self.assertIn('en top-1 1/1 | top-3 1/1 | no-result for unsupported 0/1', report)
        self.assertIn('missing_fact: 0/1', report)


if __name__ == '__main__':
    unittest.main()
