"""Citation feedback uses fake generation and never calls a remote API."""
import importlib.util
import os
from pathlib import Path
import unittest
from unittest.mock import patch


@unittest.skipUnless(importlib.util.find_spec('streamlit'), 'optional Streamlit required')
class CitationUITest(unittest.TestCase):
    def test_unknown_citation_warning_and_evidence_visible(self):
        from streamlit.testing.v1 import AppTest
        app = Path(__file__).resolve().parents[1] / 'app.py'
        with patch.dict(os.environ, {'OPENAI_API_KEY': 'test-placeholder'}), patch('llm.generate', return_value='Claim [unknown.txt]') as call:
            at = AppTest.from_file(str(app)).run(timeout=30)
            at.text_input[0].input('pump vibration')
            at.checkbox[1].check()
            at.button[0].click().run(timeout=30)
            self.assertFalse(at.exception)
            self.assertTrue(any('filename not among' in item.value for item in at.warning))
            self.assertTrue(any('pump.txt' in item.value for item in at.markdown))
            call.assert_called_once()

if __name__ == '__main__':
    unittest.main()
