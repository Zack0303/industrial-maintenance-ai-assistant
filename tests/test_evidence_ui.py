"""Exercise UI guard without sending network requests or using a real key."""
import importlib.util
import os
from pathlib import Path
import unittest
from unittest.mock import patch


@unittest.skipUnless(importlib.util.find_spec('streamlit'), 'optional Streamlit dependency required')
class EvidenceUITests(unittest.TestCase):
    def test_equipment_mismatch_keeps_document_and_blocks_remote(self):
        from streamlit.testing.v1 import AppTest
        app = Path(__file__).resolve().parents[1] / 'app.py'
        with patch.dict(os.environ, {'OPENAI_API_KEY': 'test-placeholder'}), patch('llm.generate') as call:
            at = AppTest.from_file(str(app)).run(timeout=30)
            at.text_input[0].input('What causes P-999 pump vibration?')
            at.checkbox[1].check()
            at.button[0].click().run(timeout=30)
            self.assertFalse(at.exception)
            self.assertTrue(any('equipment IDs other than' in w.value for w in at.warning))
            self.assertTrue(any('pump.txt' in m.value for m in at.markdown))
            call.assert_not_called()

    def test_interval_guard_keeps_evidence_and_never_calls_model(self):
        from streamlit.testing.v1 import AppTest
        app = Path(__file__).resolve().parents[1] / 'app.py'
        with patch.dict(os.environ, {'OPENAI_API_KEY': 'test-placeholder'}), patch('llm.generate') as call:
            at = AppTest.from_file(str(app)).run(timeout=30)
            at.text_input[0].input('What is the pump maintenance interval?')
            at.checkbox[1].check()  # remote model enabled; a fake key is set
            at.button[0].click().run(timeout=30)
            self.assertFalse(at.exception)
            self.assertTrue(any('no explicit maintenance-interval clue' in w.value for w in at.warning))
            self.assertTrue(any('pump.txt' in m.value for m in at.markdown))
            call.assert_not_called()


if __name__ == '__main__':
    unittest.main()
