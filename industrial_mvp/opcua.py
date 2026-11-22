"""Local OPC UA synthetic snapshot adapter; never connects to real equipment."""
import argparse
import asyncio
import json
import os
from industrial_mvp.contracts import DEVICES, wire_record
from industrial_mvp.store import PostgresStore
from simulator.industrial_m1 import generate

NAMESPACE = 'urn:industrial-mvp:synthetic'
ENDPOINT = 'opc.tcp://127.0.0.1:4840/industrial/'

def node_id(equipment, metric):
    return 'nsu={};s={}/{}'.format(NAMESPACE,equipment,metric)

async def make_server(scenario='normal', tick=0, endpoint=ENDPOINT, scenario_id=None):
    from asyncua import Server, ua
    from industrial_mvp.contracts import parse_time
    server = Server()
    await server.init()
    server.set_endpoint(endpoint)
    index = await server.register_namespace(NAMESPACE)
    fixtures = generate(42)['normalized']
    for device in DEVICES.values():
        obj = await server.nodes.objects.add_object(index, device['equipment_id'])
        for metric in device['points']:
            matching = [r for r in fixtures if r['scenario_id']==scenario and r['equipment_id']==device['equipment_id'] and r['metric']==metric and r['event_id'].endswith(':{:02d}'.format(tick))]
            if not matching:
                continue  # missing sample remains missing, no manufactured value
            record = wire_record(matching[0])
            if scenario_id is not None:
                record['scenario_id'] = scenario_id
            variable = await obj.add_variable(ua.NodeId('{}/{}'.format(device['equipment_id'],metric), index), metric, json.dumps(record))
            value = ua.DataValue(ua.Variant(json.dumps(record), ua.VariantType.String), SourceTimestamp=parse_time(record['source_timestamp']))
            await variable.write_value(value)
    return server

async def read_snapshot(endpoint=ENDPOINT, dsn=None):
    from asyncua import Client, ua
    store = PostgresStore(dsn or os.environ.get('INDUSTRIAL_DSN','postgresql://industrial@127.0.0.1:5432/industrial'))
    result = {'accepted':0,'duplicate':0,'quarantined':0,'missing':0}
    try:
        async with Client(url=endpoint) as client:
            for equipment, device in DEVICES.items():
                for metric in device['points']:
                    node = client.get_node(ua.NodeId('{}/{}'.format(equipment,metric), await client.get_namespace_index(NAMESPACE)))
                    try:
                        data = await node.read_data_value(raise_on_bad_status=False)
                    except ua.UaStatusCodeError as exc:
                        if exc.code != ua.StatusCodes.BadNodeIdUnknown:
                            raise
                        result['missing'] += 1
                        continue
                    if data.StatusCode.value == ua.StatusCodes.BadNodeIdUnknown:
                        result['missing'] += 1
                        continue
                    try:
                        payload = json.loads(data.Value.Value)
                        if payload.get('equipment_id') != equipment or payload.get('metric') != metric:
                            raise ValueError('OPC UA node mapping mismatch')
                        if data.SourceTimestamp is None:
                            raise ValueError('OPC UA source timestamp missing')
                        payload['source_timestamp'] = data.SourceTimestamp.isoformat()
                        payload['_opcua_status'] = data.StatusCode.value
                        raw = json.dumps(payload).encode('utf-8')
                    except (ValueError, TypeError, AttributeError) as exc:
                        # Preserve the received value and source status for investigation.
                        raw = json.dumps({'opcua_value': str(getattr(data.Value, 'Value', None)), 'opcua_status': data.StatusCode.value, 'error': str(exc)}).encode('utf-8')
                    status = store.ingest(raw, 'opcua', node_id(equipment,metric))
                    result[status] += 1
        return result
    finally:
        store.close()

async def serve(scenario, tick):
    server = await make_server(scenario,tick)
    async with server:
        print('Synthetic OPC UA server listening at',ENDPOINT,flush=True)
        await asyncio.Event().wait()

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('serve','read'))
    parser.add_argument('--scenario',default='normal',choices=('normal','sustained','jump','freeze','offline','insufficient'))
    parser.add_argument('--tick',type=int,default=0,choices=range(12))
    args = parser.parse_args()
    if args.action == 'serve': asyncio.run(serve(args.scenario,args.tick))
    else: print(json.dumps(asyncio.run(read_snapshot()),indent=2))
if __name__ == '__main__': main()
