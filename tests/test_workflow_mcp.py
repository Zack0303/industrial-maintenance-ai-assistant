"""Graph + real local MCP protocol integration, with failure-path checks."""
import importlib.util
from pathlib import Path
import unittest

from workflow_graph import run_graph

DATA = Path(__file__).resolve().parents[1] / 'data'
AVAILABLE = importlib.util.find_spec('langgraph') and importlib.util.find_spec('mcp')


@unittest.skipUnless(AVAILABLE, 'optional LangGraph and MCP dependencies required')
class GraphMCPTests(unittest.TestCase):
    def test_real_tool_and_document_evidence_remain_separate(self):
        result = run_graph('pump vibration', 'en', DATA, equipment_id='P-101')
        self.assertEqual(result['status'], 'candidates')
        self.assertEqual(result['passages'][0].source, 'pump.txt')
        self.assertEqual(result['work_order_status'], 'ok')
        self.assertEqual(result['work_orders'][0]['id'], 'WO-DEMO-001')
        self.assertTrue(result['work_orders'][0]['synthetic'])
        self.assertEqual(result['review_status'], 'not_reviewed')
        self.assertEqual(result['steps'], ['validate', 'retrieve', 'candidates', 'mcp_work_orders'])

    def test_no_records_and_invalid_input_are_distinct(self):
        for equipment, expected in [('P-999', 'no_records'), ('../x', 'invalid_input')]:
            with self.subTest(equipment=equipment):
                result = run_graph('泵振动', 'zh', DATA, equipment_id=equipment)
                self.assertEqual(result['work_order_status'], expected)
                self.assertEqual(result['work_orders'], [])
                self.assertEqual(result['status'], 'candidates')

    def test_tool_failure_preserves_document_results(self):
        async def failing(_):
            raise RuntimeError('mock failure')
        result = run_graph('pump vibration', 'en', DATA, equipment_id='P-101', lookup_fn=failing)
        self.assertEqual(result['work_order_status'], 'error')
        self.assertEqual(result['work_orders'], [])
        self.assertEqual(result['passages'][0].source, 'pump.txt')
        self.assertEqual(result['status'], 'candidates')

    def test_no_document_still_retrieves_work_orders(self):
        result = run_graph('compressor', 'en', DATA, equipment_id='P-101')
        self.assertEqual(result['status'], 'no_evidence')
        self.assertEqual(result['work_order_status'], 'ok')
        self.assertTrue(result['work_orders'])

    def test_document_error_does_not_prevent_mcp_lookup(self):
        def fail_retrieval(*_):
            raise OSError('document unavailable')
        result = run_graph('pump', 'en', DATA, retriever=fail_retrieval, equipment_id='P-101')
        self.assertEqual(result['status'], 'error')
        self.assertEqual(result['work_order_status'], 'ok')
        self.assertEqual(result['work_orders'][0]['id'], 'WO-DEMO-001')
        self.assertEqual(result['review_status'], 'not_reviewed')

    def test_tool_not_called_when_not_requested(self):
        async def failing(_):
            raise AssertionError('should not call tool')
        result = run_graph('pump vibration', 'en', DATA, lookup_fn=failing)
        self.assertNotIn('work_order_status', result)
        self.assertNotIn('mcp_work_orders', result['steps'])

    def test_conflicting_equipment_never_calls_tool_and_keeps_documents(self):
        called = []
        async def lookup_spy(equipment):
            called.append(equipment)
            raise AssertionError('lookup should be blocked')
        result = run_graph('M-202 motor temperature', 'en', DATA,
                           equipment_id='P-101', lookup_fn=lookup_spy)
        self.assertEqual(result['work_order_status'], 'equipment_mismatch')
        self.assertEqual(result['work_orders'], [])
        self.assertEqual(result['passages'][0].source, 'motor.txt')
        self.assertEqual(called, [])

    def test_blank_equipment_never_calls_tool(self):
        called = []
        async def lookup_spy(equipment):
            called.append(equipment)
            raise AssertionError('lookup should be blocked')
        result = run_graph('pump vibration', 'en', DATA, equipment_id=' ', lookup_fn=lookup_spy)
        self.assertEqual(result['work_order_status'], 'equipment_required')
        self.assertTrue(result['passages'])
        self.assertEqual(called, [])

    def test_consistent_question_and_equipment_lookup_succeeds(self):
        result = run_graph('M-202 motor temperature', 'en', DATA, equipment_id='m-202')
        self.assertEqual(result['work_order_status'], 'ok')
        self.assertEqual(result['work_orders'][0]['equipment_id'], 'M-202')
