import tempfile
import unittest
from pathlib import Path
from qa import retrieve, local_answer
from llm import generate

class QATests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / 'pump.txt').write_text('Pump vibration indicates a fictional bearing issue.\n\nPump flow may be low.', encoding='utf-8')
        self.addCleanup(self.tmp.cleanup)

    def test_matching_evidence_and_source(self):
        result = retrieve('pump vibration', self.root)
        self.assertEqual(result[0].source, 'pump.txt')
        self.assertIn('bearing', result[0].text)
        self.assertIn('[pump.txt]', local_answer(result))

    def test_no_match_and_empty_question(self):
        self.assertEqual(retrieve('compressor', self.root), [])
        self.assertEqual(retrieve('the and', self.root), [])
        self.assertIn('No matching evidence', local_answer([]))

    def test_missing_or_empty_directory(self):
        self.assertEqual(retrieve('pump', self.root / 'missing'), [])
        self.assertEqual(retrieve('pump', tempfile.mkdtemp(dir=self.root)), [])

    def test_chinese_keyword_search(self):
        (self.root / 'zh.txt').write_text('模拟示例：泵出现异常振动和噪声。', encoding='utf-8')
        results = retrieve('泵为什么会振动', self.root)
        self.assertEqual(results[0].source, 'zh.txt')
        self.assertIn('振动', results[0].text)
        self.assertEqual(retrieve('压缩机泄漏', self.root), [])

    def test_llm_needs_key_and_evidence_before_network(self):
        with self.assertRaises(ValueError):
            generate('pump', retrieve('pump', self.root), '')
        with self.assertRaises(ValueError):
            generate('pump', [], 'dummy')

if __name__ == '__main__':
    unittest.main()
