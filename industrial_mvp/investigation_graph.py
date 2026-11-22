"""Bounded local LangGraph investigation using read-only MCP evidence tools."""
import asyncio
import json
import os
import sys
from pathlib import Path
from typing import Any, TypedDict
from industrial_mvp.contracts import DEVICES, parse_time, validate_window
from industrial_mvp.investigation import build_report, _validate_series
from industrial_mvp.history import search_history
from industrial_mvp.analysis import ANALYSIS_FIELDS

ROOT = Path(__file__).resolve().parents[1]
MAX_BYTES = 1024 * 1024

class GraphState(TypedDict, total=False):
    equipment_ok: bool
    series: dict
    manual: Any
    history: Any
    analysis: Any
    trace: list
    report: dict

class ToolError(RuntimeError):
    pass

async def run_with_tool(call, scenario, equipment, start, end, limit=1000, timeout=5):
    """Execute at most six permitted read calls, each with a timeout and no retry."""
    from langgraph.graph import StateGraph, START, END
    from langsmith import tracing_context
    validate_window(equipment,'bearing_temp',start,end,limit)
    if not isinstance(scenario,str) or not scenario or len(scenario)>128:
        raise ValueError('scenario required')
    async def bounded(name,args):
        result=await asyncio.wait_for(call(name,args),timeout=timeout)
        if not isinstance(result,dict) or len(json.dumps(result,ensure_ascii=False).encode())>MAX_BYTES:
            raise ToolError('invalid or oversized tool result')
        return result
    async def equipment_node(state):
        try:
            value=await bounded('get_equipment',{'equipment_id':equipment})
            if value.get('synthetic') is not True or value.get('equipment') != DEVICES[equipment]:
                raise ToolError('untrusted equipment')
            return {'equipment_ok':True,'trace':[{'tool':'get_equipment','status':'ok'}]}
        except Exception:
            return {'equipment_ok':False,'trace':[{'tool':'get_equipment','status':'error'}]}
    async def metrics_node(state):
        values={};trace=list(state['trace'])
        for metric in ('bearing_temp','run_state'):
            try:
                if not state['equipment_ok']: raise ToolError('equipment not verified')
                args={'scenario_id':scenario,'equipment_id':equipment,'metric':metric,'start':start,'end':end,'limit':limit}
                value=await bounded('query_metrics',args)
                if not isinstance(value.get('records'),list) or len(value['records'])>limit or not isinstance(value.get('truncated'),bool):
                    raise ToolError('invalid metric response')
                _validate_series(value,scenario,equipment,metric,parse_time(start),parse_time(end))
                if any(not isinstance(row.get('delivery_id'),int) or row['delivery_id'] < 1 or not isinstance(row.get('source'),str) or not isinstance(row.get('source_point'),str) for row in value['records']):
                    raise ToolError('missing source provenance')
                values[metric]=value
                trace.append({'tool':'query_metrics','metric':metric,'status':'ok' if value['records'] else 'no_records'})
            except Exception:
                values[metric]=None
                trace.append({'tool':'query_metrics','metric':metric,'status':'error'})
        return {'series':values,'trace':trace}
    async def manual_node(state):
        trace=list(state['trace'])
        try:
            if not state['equipment_ok']: raise ToolError('equipment not verified')
            value=await bounded('retrieve_manual',{'equipment_id':equipment})
            if value.get('synthetic') is not True or value.get('status') not in ('ok','no_records'):
                raise ToolError('invalid manual result')
            manual=value.get('manual')
            fixtures=json.loads((ROOT/'fixtures/industrial/manuals.json').read_text(encoding='utf-8'))['documents']
            expected=next((d for d in fixtures if d['document_id']==DEVICES[equipment]['manual_id'] and d['model']==DEVICES[equipment]['model']),None)
            if (value['status']=='ok' and (manual is None or manual != expected)) or (value['status']=='no_records' and manual is not None):
                raise ToolError('untrusted manual')
            trace.append({'tool':'retrieve_manual','status':value['status']})
            return {'manual':manual,'trace':trace}
        except Exception:
            trace.append({'tool':'retrieve_manual','status':'error'})
            return {'manual':'ERROR','trace':trace}
    async def history_node(state):
        trace=list(state['trace'])
        try:
            if not state['equipment_ok']: raise ToolError('equipment not verified')
            value=await bounded('search_work_orders',{'equipment_id':equipment,'before':start,'days':30,'limit':5})
            if value != search_history(equipment,start):
                raise ToolError('untrusted or inconsistent synthetic history')
            trace.append({'tool':'search_work_orders','status':value['status']})
            return {'history':value,'trace':trace}
        except Exception:
            trace.append({'tool':'search_work_orders','status':'error'})
            return {'history':None,'trace':trace}
    async def analysis_node(state):
        trace=list(state['trace'])
        if not state['equipment_ok'] or any(state['series'].get(metric) is None for metric in ('bearing_temp','run_state')):
            trace.append({'tool':'get_anomaly_events','status':'skipped'})
            return {'analysis':None,'trace':trace}
        try:
            args={'scenario_id':scenario,'equipment_id':equipment,'start':start,'end':end,'limit':limit}
            value=await bounded('get_anomaly_events',args)
            if (value.get('synthetic') is not True or value.get('scenario_id')!=scenario or value.get('equipment_id')!=equipment
                or parse_time(value['window_start'])!=parse_time(start) or parse_time(value['window_end_exclusive'])!=parse_time(end)
                or value.get('status') not in ('ok','no_records') or not isinstance(value.get('rule_version'),str)
                or any(not isinstance(value.get(key),list) for key in ANALYSIS_FIELDS)):
                raise ToolError('invalid analysis context or fields')
            trace.append({'tool':'get_anomaly_events','status':value['status']})
            return {'analysis':value,'trace':trace}
        except Exception:
            trace.append({'tool':'get_anomaly_events','status':'error'})
            return {'analysis':None,'trace':trace}

    def report_node(state):
        class EvidenceCache:
            def query(self, _scenario, _equipment, metric, _start, _end, _limit):
                result=state['series'].get(metric)
                if result is None: raise ToolError('MCP query failed')
                return result
        def manual_provider(_equipment):
            if state['manual']=='ERROR': raise ValueError('MCP manual failed')
            return state['manual']
        def history_provider(_equipment, _before):
            if state['history'] is None: raise ToolError('MCP history failed')
            return state['history']
        report=build_report(EvidenceCache(),scenario,equipment,start,end,limit,manual_provider,history_provider)
        # This independent query may see newly arrived data; compare before using
        # candidate results and fail closed on any context or evidence mismatch.
        trace=state['trace']
        analysis=state['analysis']
        if analysis is None:
            report['gaps'].append('Rule-analysis tool unavailable or skipped; findings use local deterministic rules')
            report['analysis_service']={'status':trace[-1]['status']}
        else:
            expected_status='ok' if any(state['series'][metric]['records'] for metric in ('bearing_temp','run_state')) else 'no_records'
            matches=(analysis['rule_version']==report['rule_version'] and analysis['status']==expected_status
                     and all(analysis[key]==report[key] for key in ANALYSIS_FIELDS))
            if not matches:
                trace[-1]['status']='inconsistent'
                report['gaps'].append('Rule-analysis tool disagreed with selected evidence; candidate hypothesis withheld; rerun the investigation')
                report['hypotheses']=[]
                report['observations']=[observation for observation in report['observations'] if not observation.get('rule_version')]
                report['analysis_service']={'status':'inconsistent'}
            else:
                report['analysis_service']={'status':analysis['status'],'rule_version':analysis['rule_version']}
        # Preserve actual bounded calls rather than claiming direct store calls.
        report['tool_trace']=trace
        report['workflow']='langgraph + local read-only MCP + deterministic template'
        return {'report':report}
    graph=StateGraph(GraphState)
    graph.add_node('equipment',equipment_node);graph.add_node('metrics',metrics_node)
    graph.add_node('fetch_manual',manual_node);graph.add_node('fetch_history',history_node)
    graph.add_node('get_candidates',analysis_node);graph.add_node('compose_report',report_node)
    graph.add_edge(START,'equipment');graph.add_edge('equipment','metrics')
    graph.add_edge('metrics','fetch_manual');graph.add_edge('fetch_manual','fetch_history')
    graph.add_edge('fetch_history','get_candidates');graph.add_edge('get_candidates','compose_report');graph.add_edge('compose_report',END)
    with tracing_context(enabled=False):
        result=await graph.compile().ainvoke({'trace':[]})
    return result['report']

async def run_graph(scenario,equipment,start,end,limit=1000,timeout=5):
    """Connect via stdio; unavailable tools yield an explicit incomplete report."""
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client, get_default_environment
    environment=get_default_environment()
    if 'INDUSTRIAL_DSN' in os.environ:
        environment['INDUSTRIAL_DSN']=os.environ['INDUSTRIAL_DSN']
    params=StdioServerParameters(command=sys.executable,args=['-m','industrial_mvp.mcp_server'],cwd=str(ROOT),env=environment)
    async def use_server():
        async with stdio_client(params) as (reader,writer):
            async with ClientSession(reader,writer) as session:
                await session.initialize()
                async def call(name,args):
                    result=await session.call_tool(name,args)
                    if result.isError: raise ToolError('MCP tool error')
                    if result.structuredContent is not None: return result.structuredContent
                    if len(result.content)!=1 or result.content[0].type!='text': raise ToolError('unexpected MCP content')
                    if len(result.content[0].text.encode())>MAX_BYTES: raise ToolError('oversized MCP result')
                    return json.loads(result.content[0].text)
                return await run_with_tool(call,scenario,equipment,start,end,limit,timeout)
    try:
        return await asyncio.wait_for(use_server(),timeout=6*timeout+10)
    except (ValueError,TypeError):
        raise
    except Exception:
        async def unavailable(_name,_args): raise ToolError('MCP unavailable')
        return await run_with_tool(unavailable,scenario,equipment,start,end,limit,timeout)

def main():
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--scenario',required=True);p.add_argument('--equipment',required=True)
    p.add_argument('--start',required=True);p.add_argument('--end',required=True)
    args=p.parse_args()
    print(json.dumps(asyncio.run(run_graph(args.scenario,args.equipment,args.start,args.end)),ensure_ascii=False,indent=2))
if __name__ == '__main__': main()
