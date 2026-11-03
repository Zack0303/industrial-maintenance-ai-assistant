import tempfile
import unittest
from pathlib import Path
from embeddings import EmbeddingUnavailable, retrieve_semantic

class EmbeddingTests(unittest.TestCase):
    def test_empty_question_or_directory_needs_no_model(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(retrieve_semantic('', d), [])
            self.assertEqual(retrieve_semantic('pump', d), [])

    def test_missing_model_never_downloads(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / 'pump.txt').write_text('pump vibration', encoding='utf-8')
            with self.assertRaises(EmbeddingUnavailable):
                retrieve_semantic('pump', root, model_path=root / 'missing')

if __name__ == '__main__':
    unittest.main()
