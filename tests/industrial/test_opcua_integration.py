"""Requires local OPC UA dependencies and a dedicated synthetic test database."""
import asyncio
import os
import socket
import unittest
import uuid

@unittest.skipUnless(os.getenv('INDUSTRIAL_TEST_DSN') and os.getenv('INDUSTRIAL_TEST_OPCUA') == '1','requires local OPC UA and TimescaleDB')
class OPCUAIntegration(unittest.TestCase):
    def test_snapshot_mapping_status_and_missing_node(self):
        async def run():
            from asyncua import ua
            from industrial_mvp.opcua import make_server, read_snapshot, NAMESPACE
            from industrial_mvp.store import PostgresStore
            with socket.socket() as probe:
                probe.bind(('127.0.0.1',0))
                port = probe.getsockname()[1]
            endpoint = 'opc.tcp://127.0.0.1:{}/industrial/'.format(port)
            scenario = 'opc-test-' + uuid.uuid4().hex
            # The offline scenario intentionally has no P-101 nodes at tick 6.
            server = await make_server('offline', 6, endpoint, scenario)
            index = await server.get_namespace_index(NAMESPACE)
            node = server.get_node(ua.NodeId('P-102/bearing_temp',index))
            data = await node.read_data_value()
            data = ua.DataValue(data.Value, StatusCode_=ua.StatusCode(ua.StatusCodes.Uncertain), SourceTimestamp=data.SourceTimestamp)
            await node.write_value(data)
            async with server:
                result = await read_snapshot(endpoint, os.environ['INDUSTRIAL_TEST_DSN'])
                self.assertEqual(result, {'accepted':8,'duplicate':0,'quarantined':0,'missing':4})
                replay = await read_snapshot(endpoint, os.environ['INDUSTRIAL_TEST_DSN'])
                self.assertEqual(replay['duplicate'], 8)
            store = PostgresStore(os.environ['INDUSTRIAL_TEST_DSN'])
            try:
                result = store.query(scenario,'P-102','bearing_temp','2026-01-01T00:00:00Z','2026-01-01T00:00:12Z')
                self.assertEqual(len(result['records']),1)
                record = result['records'][0]
                self.assertIn('bad_source_quality',record['quality_flags'])
                self.assertEqual(record['source'],'opcua')
                self.assertEqual(record['source_point'],'nsu=urn:industrial-mvp:synthetic;s=P-102/bearing_temp')
                self.assertEqual(record['source_timestamp'],'2026-01-01T00:00:06+00:00')
            finally: store.close()
        asyncio.run(run())
