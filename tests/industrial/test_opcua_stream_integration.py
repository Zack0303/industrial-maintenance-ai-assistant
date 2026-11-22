"""Actual local OPC UA subscription, disconnect and recovery of latest value."""
import asyncio
import os
import socket
import unittest
import uuid

@unittest.skipUnless(os.getenv('INDUSTRIAL_TEST_DSN') and os.getenv('INDUSTRIAL_TEST_OPCUA')=='1','requires local synthetic OPC UA and TimescaleDB')
class OPCUAStreamIntegration(unittest.TestCase):
    def test_subscription_reconnect_does_not_invent_missing_samples(self):
        async def run():
            from industrial_mvp.opcua import make_server
            from industrial_mvp.opcua_stream import subscribe_forever, write_tick
            from industrial_mvp.store import PostgresStore
            from industrial_mvp.contracts import wire_record, parse_time
            from industrial_mvp.opcua import NAMESPACE
            from simulator.industrial_m1 import generate
            from asyncua import ua
            import json
            with socket.socket() as probe:
                probe.bind(('127.0.0.1',0));port=probe.getsockname()[1]
            endpoint='opc.tcp://127.0.0.1:{}/industrial/'.format(port)
            scenario='opc-stream-'+uuid.uuid4().hex
            stop=asyncio.Event();ready=asyncio.Event();events=[]
            server=await make_server('normal',0,endpoint,scenario)
            await server.start()
            task=asyncio.create_task(subscribe_forever(os.environ['INDUSTRIAL_TEST_DSN'],endpoint,stop,events.append,ready,retry_delay=.1,check_interval=.1))
            def ids():
                store=PostgresStore(os.environ['INDUSTRIAL_TEST_DSN'])
                try:
                    result=store.query(scenario,'P-101','bearing_temp','2026-01-01T00:00:00Z','2026-01-01T00:00:12Z')
                    return {r['event_id'].split(':')[-1] for r in result['records']}
                finally:store.close()
            async def wait_for(predicate):
                for _ in range(150):
                    if predicate():return
                    if task.done():raise RuntimeError('subscriber stopped: {}'.format(task.exception()))
                    await asyncio.sleep(.1)
                self.fail('timeout; received {} status events'.format(len(events)))
            try:
                await asyncio.wait_for(ready.wait(),10)
                await wait_for(lambda:'00' in ids())
                await write_tick(server,'normal',1,scenario)
                await wait_for(lambda:'01' in ids())
                await server.stop();server=None
                await wait_for(lambda:any(e['event']=='disconnected' for e in events))
                # Samples 02 and 03 were never cached; restart exposes only the latest value 04.
                server=await make_server('normal',4,endpoint,scenario)
                await server.start()
                await wait_for(lambda:sum(e['event']=='connected' for e in events)>=2)
                await wait_for(lambda:'04' in ids())
                await write_tick(server,'normal',5,scenario)
                await wait_for(lambda:'05' in ids())
                self.assertEqual(ids(),{'00','01','04','05'})
                item=next(wire_record(r) for r in generate(42)['normalized'] if r['scenario_id']=='normal' and r['equipment_id']=='P-101' and r['metric']=='bearing_temp' and r['event_id'].endswith(':06'))
                item['scenario_id']=scenario
                index=await server.get_namespace_index(NAMESPACE)
                node=server.get_node(ua.NodeId('P-101/bearing_temp',index))
                value=ua.DataValue(ua.Variant(json.dumps(item),ua.VariantType.String),StatusCode_=ua.StatusCode(ua.StatusCodes.Uncertain),SourceTimestamp=parse_time(item['source_timestamp']))
                await node.write_value(value)
                await wait_for(lambda:'06' in ids())
                store=PostgresStore(os.environ['INDUSTRIAL_TEST_DSN'])
                try:
                    result=store.query(scenario,'P-101','bearing_temp','2026-01-01T00:00:00Z','2026-01-01T00:00:12Z')
                    flagged=next(r for r in result['records'] if r['event_id'].endswith(':06'))
                    self.assertIn('bad_source_quality',flagged['quality_flags'])
                finally:store.close()
            finally:
                stop.set()
                try: await asyncio.wait_for(task,10)
                finally:
                    if server is not None: await server.stop()
        asyncio.run(run())
