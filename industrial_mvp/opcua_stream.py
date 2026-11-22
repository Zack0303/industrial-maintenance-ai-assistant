"""Local synthetic OPC UA streaming and reconnect; not for real equipment."""
import argparse
import asyncio
import json
import os
from datetime import datetime, timezone
from industrial_mvp.contracts import DEVICES, parse_time, wire_record
from industrial_mvp.opcua import ENDPOINT, NAMESPACE, make_server, node_id
from industrial_mvp.store import PostgresStore
from simulator.industrial_m1 import generate


def emit(callback, event, **details):
    if callback:
        callback({'event':event, 'at':datetime.now(timezone.utc).isoformat(), **details})

async def write_tick(server, scenario, tick, scenario_id=None):
    """Emit one pre-generated tick. Absent fixture values are not invented."""
    from asyncua import ua
    index=await server.get_namespace_index(NAMESPACE)
    records=[r for r in generate(42)['normalized'] if r['scenario_id']==scenario and r['event_id'].endswith(':{:02d}'.format(tick))]
    for row in records:
        payload=wire_record(row)
        if scenario_id is not None: payload['scenario_id']=scenario_id
        node=server.get_node(ua.NodeId('{}/{}'.format(row['equipment_id'],row['metric']),index))
        value=ua.DataValue(ua.Variant(json.dumps(payload),ua.VariantType.String),SourceTimestamp=parse_time(row['source_timestamp']))
        await node.write_value(value)
    return len(records)

async def stream_server(scenario='normal',interval=1.0,endpoint=ENDPOINT,scenario_id=None):
    if not 0.1 <= interval <= 60: raise ValueError('interval must be 0.1..60 seconds')
    if scenario_id is not None and (not scenario_id.strip() or len(scenario_id)>128): raise ValueError('invalid synthetic scenario id')
    server=await make_server(scenario,0,endpoint,scenario_id)
    async with server:
        print('Synthetic OPC UA stream listening:',endpoint,flush=True)
        for tick in range(1,12):
            await asyncio.sleep(interval)
            await write_tick(server,scenario,tick,scenario_id)
        print('Synthetic replay finished; retaining last values until stopped',flush=True)
        await asyncio.Event().wait()


def encode_notification(value, data_value, equipment, metric):
    """Retain source timestamp/status or quarantine unparseable source data."""
    code=data_value.StatusCode.value if data_value.StatusCode is not None else None
    try:
        payload=json.loads(value)
        if not isinstance(payload,dict) or payload.get('equipment_id')!=equipment or payload.get('metric')!=metric:
            raise ValueError('node mapping mismatch')
        if data_value.SourceTimestamp is None: raise ValueError('source timestamp missing')
        payload['source_timestamp']=data_value.SourceTimestamp.isoformat()
        payload['_opcua_status']=code
        return json.dumps(payload).encode('utf-8')
    except (ValueError,TypeError,AttributeError) as exc:
        return json.dumps({'opcua_value':str(value),'opcua_status':code,'error':str(exc)}).encode('utf-8')

async def subscribe_forever(dsn,endpoint=ENDPOINT,stop_event=None,on_status=None,ready_event=None,retry_delay=0.5,check_interval=0.5):
    """Reconnect from latest values; no claim of replay for samples lost offline."""
    from asyncua import Client, ua
    stop_event=stop_event or asyncio.Event()
    if retry_delay<=0 or check_interval<=0: raise ValueError('intervals must be positive')
    while not stop_event.is_set():
        store=None
        failure=asyncio.Event()
        try:
            store=PostgresStore(dsn)
            async with Client(url=endpoint,timeout=2,watchdog_intervall=1) as client:
                index=await client.get_namespace_index(NAMESPACE)
                nodes=[]
                mapping={}
                for equipment,device in DEVICES.items():
                    for metric in device['points']:
                        node=client.get_node(ua.NodeId('{}/{}'.format(equipment,metric),index))
                        nodes.append(node);mapping[node.nodeid.to_string()]=(equipment,metric)
                class Handler:
                    def datachange_notification(self,node,value,data):
                        try:
                            equipment,metric=mapping[node.nodeid.to_string()]
                            raw=encode_notification(value,data.monitored_item.Value,equipment,metric)
                            status=store.ingest(raw,'opcua',node_id(equipment,metric))
                            emit(on_status,'delivery',status=status,equipment_id=equipment,metric=metric)
                        except Exception as exc:
                            emit(on_status,'processing_error',error=type(exc).__name__)
                            failure.set()
                    def status_change_notification(self,status):
                        emit(on_status,'subscription_status',status=str(status))
                        failure.set()
                sub=await client.create_subscription(100,Handler())
                handles=await sub.subscribe_data_change(nodes,queuesize=100,sampling_interval=20)
                if any(isinstance(handle,ua.StatusCode) and handle.is_bad() for handle in handles):
                    raise RuntimeError('one or more monitored items failed')
                emit(on_status,'connected')
                if ready_event: ready_event.set()
                while not stop_event.is_set() and not failure.is_set():
                    # An explicit read provides prompt loss detection independent of watchdog timings.
                    await asyncio.wait_for(client.nodes.server_state.read_value(),timeout=2)
                    try: await asyncio.wait_for(stop_event.wait(),timeout=check_interval)
                    except asyncio.TimeoutError: pass
                if failure.is_set(): raise RuntimeError('subscription or database failure')
                await sub.delete()
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            if not stop_event.is_set():
                emit(on_status,'disconnected',error=type(exc).__name__)
                if ready_event: ready_event.clear()
                try: await asyncio.wait_for(stop_event.wait(),timeout=retry_delay)
                except asyncio.TimeoutError: pass
        finally:
            if store is not None: store.close()
    emit(on_status,'stopped')

async def _run_subscriber():
    stop=asyncio.Event()
    def show(event): print(json.dumps(event),flush=True)
    await subscribe_forever(os.environ.get('INDUSTRIAL_DSN','postgresql://industrial@127.0.0.1:5432/industrial'),stop_event=stop,on_status=show)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('serve','subscribe'))
    parser.add_argument('--scenario',choices=('normal','sustained','jump','freeze','offline','insufficient'),default='normal')
    parser.add_argument('--interval',type=float,default=1.0)
    parser.add_argument('--scenario-id',help='Optional synthetic namespace; choose a different ID for each protocol run')
    args=parser.parse_args()
    try:
        if args.action=='serve': asyncio.run(stream_server(args.scenario,args.interval,scenario_id=args.scenario_id))
        else: asyncio.run(_run_subscriber())
    except KeyboardInterrupt:
        pass
if __name__=='__main__': main()
