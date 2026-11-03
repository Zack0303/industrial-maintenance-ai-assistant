"""Real stdio subprocess tests; skipped if the optional MCP SDK is not installed."""
import asyncio
import importlib.util
from pathlib import Path
import unittest

from mock_mcp.client import lookup, MockMCPError


@unittest.skipUnless(importlib.util.find_spec('mcp'), 'optional MCP SDK not installed')
class MCPStdioTests(unittest.TestCase):
    def test_protocol_discovery_and_fictional_match(self):
        response = asyncio.run(lookup('P-101'))
        self.assertEqual(response['tools'], ['search_mock_work_orders'])
        self.assertEqual(response['result']['status'], 'ok')
        self.assertEqual(response['result']['records'][0]['equipment_id'], 'P-101')
        self.assertTrue(all(r['synthetic'] for r in response['result']['records']))

    def test_no_match_and_invalid_are_distinct(self):
        empty = asyncio.run(lookup('P-999'))['result']
        invalid = asyncio.run(lookup('../test'))['result']
        self.assertEqual(empty, {'status': 'ok', 'records': []})
        self.assertEqual(invalid['status'], 'invalid_input')

    def test_server_failure_not_a_no_match(self):
        with self.assertRaises(MockMCPError):
            asyncio.run(lookup('P-101', server=Path('/no/such/mock_mcp_server.py'), timeout=5))


if __name__ == '__main__':
    unittest.main()
