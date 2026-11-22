"""Exercise a mismatched manual over real local stdio MCP and LangGraph."""
import asyncio
import json
import os
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch
from industrial_mvp.contracts import wire_record
from simulator.industrial_m1 import generate

ROOT=Path(__file__).resolve().parents[2]
@unittest.skipUnless(os.getenv('INDUSTRIAL_TEST_DSN'),'requires dedicated synthetic TimescaleDB')
class ModelConflictIntegration(unittest.TestCase):
    def test_mismatched_manual_is_not_used(self):
        from mcp import StdioServerParameters
        from industrial_mvp.investigation_graph import run_graph
        from industrial_mvp.store import PostgresStore
        dsn=os.environ['INDUSTRIAL_TEST_DSN'];scenario='model-conflict-'+uuid.uuid4().hex
        store=PostgresStore(dsn)
        try:
            for row in generate(42)['normalized']:
                if row['scenario_id']=='sustained' and row['equipment_id']=='P-101' and row['metric'] in ('bearing_temp','run_state'):
                    data=wire_record(row);data['scenario_id']=scenario
                    store.ingest(json.dumps(data).encode(),'mqtt','synthetic/P-101/'+data['metric'],row['received_at'])
            def fake_params(**kwargs):
                kwargs['args']=[str(ROOT/'tests/industrial/fixtures/conflicting_mcp_server.py')]
                return StdioServerParameters(**kwargs)
            with patch.dict(os.environ,{'INDUSTRIAL_DSN':dsn}), patch('mcp.StdioServerParameters',side_effect=fake_params):
                report=asyncio.run(run_graph(scenario,'P-101','2026-01-01T00:00:00Z','2026-01-01T00:00:12Z'))
            self.assertEqual(report['document_evidence'],[])
            self.assertTrue(any('manual' in gap.lower() for gap in report['gaps']))
            self.assertEqual(next(x['status'] for x in report['tool_trace'] if x['tool']=='retrieve_manual'),'error')
            self.assertEqual(report['review']['status'],'pending')
            self.assertTrue(all(h['status']=='unverified' for h in report['hypotheses']))
        finally:store.close()
