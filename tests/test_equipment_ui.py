"""Exercise equipment identity guard without a remote call."""
import importlib.util
import os
from pathlib import Path
import unittest
from unittest.mock import patch


@unittest.skipUnless(all(importlib.util.find_spec(p) for p in ('streamlit', 'langgraph', 'mcp')), 'optional UI/graph/MCP dependencies required')
class EquipmentUITests(unittest.TestCase):
    def test_question_mcp_conflict_blocks_summary_and_keeps_evidence(self):
        from streamlit.testing.v1 import AppTest
        app = Path(__file__).resolve().parents[1] / 'app.py'
        with patch.dict(os.environ, {'OPENAI_API_KEY': 'test-placeholder'}), patch('llm.generate') as generate:
            at = AppTest.from_file(str(app)).run(timeout=30)
            at.checkbox[0].check().run()
            at.checkbox[1].check().run()
            self.assertEqual(at.text_input[0].value, '')
            at.text_input[0].input('P-101')
            at.text_input[1].input('M-202 motor temperature')
            at.checkbox[2].check()
            at.button[0].click().run(timeout=30)
            self.assertFalse(at.exception)
            self.assertTrue(any('conflicts with the question' in w.value for w in at.warning))
            self.assertTrue(any('motor.txt' in m.value for m in at.markdown))
            self.assertFalse(at.json)
            generate.assert_not_called()

    def test_blank_equipment_requests_input_no_mock_lookup(self):
        from streamlit.testing.v1 import AppTest
        app = Path(__file__).resolve().parents[1] / 'app.py'
        at = AppTest.from_file(str(app)).run(timeout=30)
        at.checkbox[0].check().run()
        at.checkbox[1].check().run()
        at.text_input[1].input('pump vibration')
        at.button[0].click().run(timeout=30)
        self.assertFalse(at.exception)
        self.assertTrue(any('Enter an equipment ID' in w.value for w in at.warning))
        self.assertTrue(any('pump.txt' in m.value for m in at.markdown))
        self.assertFalse(at.json)
