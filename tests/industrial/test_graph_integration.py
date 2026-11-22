import asyncio
import json
import os
import unittest
import uuid
from unittest.mock import patch
from industrial_mvp.contracts import wire_record
from simulator.industrial_m1 import generate

@unittest.skipUnless(os.getenv('INDUSTRIAL_TEST_DSN'),'requires dedicated synthetic TimescaleDB')
class GraphIntegration(unittest.TestCase):
    def test_real_mcp_graph_and_database(self):
        from industrial_mvp.store import PostgresStore
        from industrial_mvp.investigation_graph import run_graph
        scenario='graph-test-'+uuid.uuid4().hex
        start='2026-01-01T00:00:00Z';end='2026-01-01T00:00:12Z'
        store=PostgresStore(os.environ['INDUSTRIAL_TEST_DSN'])
        try:
            for r in generate(42)['normalized']:
                if r['scenario_id']=='sustained' and r['equipment_id']=='P-101' and r['metric'] in ('bearing_temp','run_state'):
                    item=wire_record(r);item['scenario_id']=scenario
                    self.assertEqual(store.ingest(json.dumps(item).encode(),'mqtt','synthetic/P-101/'+item['metric'],r['received_at']),'accepted')
            with patch.dict(os.environ,{'INDUSTRIAL_DSN':os.environ['INDUSTRIAL_TEST_DSN']}):
                report=asyncio.run(run_graph(scenario,'P-101',start,end))
            self.assertEqual([x['status'] for x in report['tool_trace']],['ok']*6)
            self.assertEqual(len(report['hypotheses']),1)
            self.assertEqual(len(report['evidence_records']),24)
            self.assertTrue(all(r['delivery_id'] for r in report['evidence_records']))
            self.assertEqual(report['review']['status'],'pending')
            self.assertEqual(report['document_evidence'][0]['model'],'SYN-P100')
            self.assertEqual(report['work_order_context']['status'],'ok')
            self.assertEqual(report['work_order_evidence'][0]['id'],'WO-DEMO-001')
            self.assertEqual(report['work_order_evidence'][0]['observed_at'],'2025-12-20T10:00:00Z')
            self.assertEqual(report['work_order_evidence'][0]['timestamp_basis'],'synthetic_fixture')
        finally: store.close()
