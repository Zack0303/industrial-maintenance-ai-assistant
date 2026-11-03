import tempfile
import unittest
from pathlib import Path
from evaluation.run import evaluate


class EvaluationTests(unittest.TestCase):
    def test_paragraph_match_and_no_answer_false_positive(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'pump.txt').write_text('Pump vibration bearing.\n\nPump flow strainer.', encoding='utf-8')
            cases = [
                {'id': '1', 'language': 'en', 'category': 'direct', 'question': 'pump flow', 'expected_source': 'pump.txt', 'expected_text': 'flow strainer'},
                {'id': '2', 'language': 'en', 'category': 'unanswerable', 'question': 'pump interval', 'expected_source': None, 'expected_text': None},
            ]
            first, second = evaluate(cases, root)
            self.assertTrue(first['top1'])
            self.assertTrue(first['top3'])
            self.assertFalse(second['passed'])
            self.assertIsNone(second['top1'])


if __name__ == '__main__':
    unittest.main()
