"""Report integration using only dedicated synthetic TimescaleDB rows."""
import json
import os
import unittest
import uuid
from industrial_mvp.contracts import wire_record
from industrial_mvp.investigation import build_report
from simulator.industrial_m1 import generate

@unittest.skipUnless(os.getenv('INDUSTRIAL_TEST_DSN'), 'requires dedicated synthetic TimescaleDB')
class InvestigationIntegration(unittest.TestCase):
    def test_report_record_lineage_and_device_window(self):
        from industrial_mvp.store import PostgresStore
        scenario='report-test-'+uuid.uuid4().hex
        store=PostgresStore(os.environ['INDUSTRIAL_TEST_DSN'])
        start='2026-01-01T00:00:00Z';end='2026-01-01T00:00:12Z'
        try:
            records=[r for r in generate(42)['normalized'] if r['scenario_id']=='sustained' and r['equipment_id']=='P-101' and r['metric'] in ('bearing_temp','run_state')]
            for row in records:
                item=wire_record(row);item['scenario_id']=scenario
                self.assertEqual(store.ingest(json.dumps(item).encode(),'mqtt','synthetic/P-101/'+item['metric'],row['received_at']), 'accepted')
            report=build_report(store,scenario,'P-101',start,end)
            self.assertEqual(len(report['evidence_records']),24)
            self.assertEqual(len(report['hypotheses']),1)
            ids=set(report['hypotheses'][0]['supporting_evidence_ids'])
            self.assertEqual(len(ids),12)
            byid={r['event_id']:r for r in report['evidence_records']}
            self.assertTrue(ids.issubset(byid))
            with store.connection.cursor() as cur:
                for event in ids:
                    evidence=byid[event]
                    cur.execute('SELECT payload,source_point FROM industrial.deliveries WHERE delivery_id=%s',(evidence['delivery_id'],))
                    payload,point=cur.fetchone()
                    raw=json.loads(bytes(payload))
                    self.assertEqual((raw['scenario_id'],raw['equipment_id'],raw['event_id']),(scenario,'P-101',event))
                    self.assertEqual(point,evidence['source_point'])
            self.assertEqual(report['review']['status'],'pending')
        finally: store.close()
