"""Opt in only with a dedicated initialized synthetic test database."""
import json
import os
import unittest
import uuid
from industrial_mvp.contracts import wire_record
from simulator.industrial_m1 import generate

@unittest.skipUnless(os.getenv('INDUSTRIAL_TEST_DSN'), 'set INDUSTRIAL_TEST_DSN for dedicated TimescaleDB integration')
class TimescaleIntegration(unittest.TestCase):
    def test_dedup_lineage_and_quarantine(self):
        from industrial_mvp.store import PostgresStore
        store = PostgresStore(os.environ['INDUSTRIAL_TEST_DSN'])
        try:
            item = wire_record(generate(42)['normalized'][0])
            item['scenario_id'] = 'test-' + uuid.uuid4().hex
            raw = json.dumps(item).encode()
            self.assertEqual(store.ingest(raw,'mqtt','synthetic/P-101/bearing_temp','2026-01-01T00:00:01Z'), 'accepted')
            self.assertEqual(store.ingest(raw,'mqtt','synthetic/P-101/bearing_temp','2026-01-01T00:00:02Z'), 'duplicate')
            item['value'] = 99
            self.assertEqual(store.ingest(json.dumps(item).encode(),'mqtt','synthetic/P-101/bearing_temp','2026-01-01T00:00:03Z'), 'quarantined')
            self.assertEqual(store.ingest(b'{', 'mqtt', 'synthetic/P-101/bearing_temp','2026-01-01T00:00:04Z'), 'quarantined')
            rows = store.query(item['scenario_id'],'P-101','bearing_temp','2026-01-01T00:00:00Z','2026-01-01T00:00:12Z')
            self.assertEqual(len(rows['records']),1)
            delivery_id = rows['records'][0]['delivery_id']
            with store.connection.cursor() as cur:
                cur.execute('SELECT payload FROM industrial.deliveries WHERE delivery_id=%s', (delivery_id,))
                self.assertEqual(bytes(cur.fetchone()[0]),raw)
        finally:
            store.close()

    def test_topic_mismatch_is_quarantined_without_normalization(self):
        from industrial_mvp.store import PostgresStore
        store = PostgresStore(os.environ['INDUSTRIAL_TEST_DSN'])
        try:
            item = wire_record(generate(42)['normalized'][0])
            item['scenario_id'] = 'mismatch-' + uuid.uuid4().hex
            payload = json.dumps(item).encode()
            self.assertEqual(store.ingest(payload, 'mqtt-topic-mismatch', 'synthetic/P-102/bearing_temp', '2026-01-01T00:00:01Z'), 'quarantined')
            with store.connection.cursor() as cur:
                cur.execute('SELECT status, reason FROM industrial.deliveries WHERE payload=%s ORDER BY delivery_id DESC LIMIT 1', (payload,))
                status, reason = cur.fetchone()
                self.assertEqual(status, 'quarantined')
                self.assertIn('topic', reason)
                cur.execute('SELECT count(*) FROM industrial.measurements WHERE scenario_id=%s', (item['scenario_id'],))
                self.assertEqual(cur.fetchone()[0], 0)
        finally:
            store.close()
