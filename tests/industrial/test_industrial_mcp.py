"""Actual stdio MCP transport with bounded local synthetic tools."""
import asyncio
import json
import os
import sys
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
@unittest.skipUnless(os.getenv('INDUSTRIAL_TEST_DSN'),'requires dedicated synthetic TimescaleDB')
class MCPIntegration(unittest.TestCase):
    def test_tools_and_bounded_query(self):
        async def run():
            from mcp import ClientSession, StdioServerParameters
            from mcp.client.stdio import stdio_client
            params=StdioServerParameters(command=sys.executable,args=['-m','industrial_mvp.mcp_server'],cwd=str(ROOT),env={**os.environ, 'INDUSTRIAL_DSN':os.environ['INDUSTRIAL_TEST_DSN']})
            async with stdio_client(params) as (reader,writer):
                async with ClientSession(reader,writer) as session:
                    await session.initialize()
                    names={t.name for t in (await session.list_tools()).tools}
                    self.assertEqual(names,{'get_equipment','query_metrics','retrieve_manual','search_work_orders','get_anomaly_events'})
                    equipment=await session.call_tool('get_equipment',{'equipment_id':'P-101'})
                    self.assertFalse(equipment.isError)
                    unpack=lambda r: r.structuredContent if r.structuredContent is not None else json.loads(r.content[0].text)
                    self.assertEqual(unpack(equipment)['equipment']['model'],'SYN-P100')
                    manual=await session.call_tool('retrieve_manual',{'equipment_id':'P-101'})
                    self.assertEqual(unpack(manual)['manual']['model'],'SYN-P100')
                    history=await session.call_tool('search_work_orders',{'equipment_id':'P-101','before':'2026-01-01T00:00:00Z'})
                    self.assertEqual(unpack(history)['records'][0]['id'],'WO-DEMO-001')
                    self.assertEqual(unpack(history)['records'][0]['observed_at'],'2025-12-20T10:00:00Z')
                    no_history=await session.call_tool('search_work_orders',{'equipment_id':'P-102','before':'2026-01-01T00:00:00Z'})
                    self.assertEqual(unpack(no_history)['status'],'no_records')
                    unrelated=await session.call_tool('search_work_orders',{'equipment_id':'P-101','before':'2026-03-01T00:00:00Z'})
                    self.assertEqual(unpack(unrelated)['status'],'no_relevant_records')
                    args={'scenario_id':'definitely-empty-synthetic-scenario','equipment_id':'P-101','metric':'bearing_temp','start':'2026-01-01T00:00:00Z','end':'2026-01-01T00:00:12Z','limit':10}
                    empty=await session.call_tool('query_metrics',args)
                    self.assertFalse(empty.isError)
                    self.assertEqual(unpack(empty)['records'],[])
                    analysis_args={'scenario_id':'definitely-empty-synthetic-scenario','equipment_id':'P-101','start':'2026-01-01T00:00:00Z','end':'2026-01-01T00:00:12Z','limit':10}
                    empty_analysis=await session.call_tool('get_anomaly_events',analysis_args)
                    self.assertFalse(empty_analysis.isError)
                    self.assertEqual(unpack(empty_analysis)['status'],'no_records')
                    self.assertEqual(unpack(empty_analysis)['hypotheses'],[])
                    analysis_args['equipment_id']='P-999'
                    self.assertTrue((await session.call_tool('get_anomaly_events',analysis_args)).isError)
                    args['equipment_id']='P-999'
                    invalid=await session.call_tool('query_metrics',args)
                    self.assertTrue(invalid.isError)
        asyncio.run(asyncio.wait_for(run(),timeout=20))
