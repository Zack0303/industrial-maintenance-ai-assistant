"""Synthetic deterministic investigation, not a maintenance or diagnosis authority."""
import json
import math
import uuid
from collections import Counter
from pathlib import Path
from industrial_mvp.contracts import DEVICES, parse_time, validate_window
from industrial_mvp.quality_rules import detect
from industrial_mvp.history import search_history

ROOT = Path(__file__).resolve().parents[1]
RULE_VERSION = 'example-1.0'
BLOCKING_FLAGS = {'bad_source_quality', 'future_timestamp', 'suspect_jump', 'suspect_frozen'}


def _validate_series(series, scenario, equipment, metric, start, end):
    """Never silently accept records from a different device, time or scenario."""
    if (series.get('scenario_id'),series.get('equipment_id'),series.get('metric')) != (scenario,equipment,metric):
        raise ValueError('series context mismatch')
    if parse_time(series['window_start']) != start or parse_time(series['window_end_exclusive']) != end:
        raise ValueError('series window mismatch')
    seen = set()
    for row in series['records']:
        ts = parse_time(row['source_timestamp'])
        if not start <= ts < end or not isinstance(row.get('event_id'), str) or not row['event_id']:
            raise ValueError('invalid record reference')
        if row['event_id'] in seen:
            raise ValueError('duplicate record reference')
        seen.add(row['event_id'])
        value = row.get('value')
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError('invalid record value')
        if row.get('unit') != ('degC' if metric == 'bearing_temp' else '1'):
            raise ValueError('invalid record unit')
        if metric == 'run_state' and value not in (0,1):
            raise ValueError('invalid running state')
        if not isinstance(row.get('quality_flags'), list) or not all(isinstance(f,str) for f in row['quality_flags']):
            raise ValueError('invalid quality flags')


def build_report(store, scenario, equipment, start, end, limit=1000, manual_provider=None, history_provider=None):
    """Query independent bounded series and return a provenance-bearing report.

    Query exceptions are distinct from empty results; never infer a device failure
    from missing or untrustworthy data. Thresholds are fictional teaching values.
    """
    a,b = validate_window(equipment,'bearing_temp',start,end,limit)
    if not isinstance(scenario,str) or not scenario or len(scenario)>128:
        raise ValueError('scenario required')
    report = {'synthetic':True,'investigation_id':str(uuid.uuid4()),'scenario_id':scenario,'equipment_id':equipment,
              'window_start':a.isoformat(),'window_end_exclusive':b.isoformat(),
              'rule_version':RULE_VERSION,'generation_method':'deterministic synthetic template',
              'observations':[],'hypotheses':[],'data_quality':[], 'quality_findings':[], 'gaps':[],
              'recommendations':[], 'document_evidence':[], 'work_order_evidence':[],
              'review':{'status':'pending','reviewer':None,'reviewed_at':None},'tool_trace':[], 'evidence_records':[]}
    series = {}
    for metric in ('bearing_temp','run_state'):
        try:
            result = store.query(scenario,equipment,metric,start,end,limit)
            _validate_series(result,scenario,equipment,metric,a,b)
            series[metric] = result
            report['tool_trace'].append({'tool':'query_metrics','metric':metric,'status':'ok' if result['records'] else 'no_records'})
        except Exception:
            report['tool_trace'].append({'tool':'query_metrics','metric':metric,'status':'error'})
            report['gaps'].append('{} query failed or returned inconsistent context'.format(metric))
    device = DEVICES[equipment]
    try:
        docs=json.loads((ROOT/'fixtures/industrial/manuals.json').read_text(encoding='utf-8'))['documents']
        expected=next((d for d in docs if d['document_id']==device['manual_id'] and d['model']==device['model']),None)
        manual=manual_provider(equipment) if manual_provider else expected
        if manual is not None and manual != expected:
            raise ValueError('manual does not match known synthetic fixture')
        if manual and manual.get('sections'):
            report['document_evidence'].append({'document_id':manual['document_id'],'version':manual['version'],'model':manual['model'],'section_id':manual['sections'][0]['section_id'],'text':manual['sections'][0]['text']})
            report['tool_trace'].append({'tool':'retrieve_manual','status':'ok'})
        else:
            report['gaps'].append('No applicable model-matched synthetic manual')
            report['tool_trace'].append({'tool':'retrieve_manual','status':'no_records'})
    except (OSError,ValueError,KeyError,TypeError):
        report['gaps'].append('Synthetic manual lookup failed')
        report['tool_trace'].append({'tool':'retrieve_manual','status':'error'})
    try:
        expected_history=search_history(equipment,start)
        history=history_provider(equipment,start) if history_provider else expected_history
        if history != expected_history:
            raise ValueError('unexpected or untrusted synthetic history')
        report['work_order_evidence']=history['records']
        report['work_order_context']={'status':history['status'],'window_start':history['window_start'],
                                      'window_end_exclusive':history['window_end_exclusive'],'truncated':history['truncated']}
        report['tool_trace'].append({'tool':'search_work_orders','status':history['status']})
        if history['status']=='no_records':
            report['gaps'].append('No synthetic maintenance records for this device')
        elif history['status']=='no_relevant_records':
            report['gaps'].append('No synthetic maintenance records in the 30-day history window')
        if history['truncated']:
            report['gaps'].append('Synthetic maintenance history was truncated')
    except Exception:
        report['work_order_context']={'status':'error'}
        report['tool_trace'].append({'tool':'search_work_orders','status':'error'})
        report['gaps'].append('Synthetic maintenance history query failed or returned untrusted data')
    return _analyze_series(report,series,a,b)


def _analyze_series(report,series,a,b):
    """Shared deterministic rules; never treats findings as confirmed causes."""
    if len(series) != 2:
        report['recommendations'].append('Request missing evidence and an engineer review; no root cause is confirmed.')
        return report
    temperatures=series['bearing_temp']['records']
    states=series['run_state']['records']
    for metric, rows in (('bearing_temp',temperatures),('run_state',states)):
        for row in rows:
            report['evidence_records'].append({k:row.get(k) for k in ('event_id','source_timestamp','value','unit','quality_flags','delivery_id','source','source_point') } | {'metric':metric})
    if any(s.get('truncated') for s in series.values()):
        report['gaps'].append('Query result truncated; window completeness cannot be assessed')
    seconds=int((b-a).total_seconds())
    for metric, rows in (('bearing_temp',temperatures),('run_state',states)):
        observed={int((parse_time(r['source_timestamp'])-a).total_seconds()) for r in rows}
        missing=max(0,seconds-len(observed))
        flags=Counter(flag for row in rows for flag in row['quality_flags'])
        report['data_quality'].append({'metric':metric,'records':len(rows),'missing_seconds':None if series[metric]['truncated'] else missing,'flags':dict(flags)})
        if missing and not series[metric]['truncated']:
            report['gaps'].append('{} has {} missing sample seconds'.format(metric,missing))
        if len(observed) != len(rows):
            report['gaps'].append('{} has multiple samples in at least one second'.format(metric))
    if temperatures:
        report['observations'].append({'text':'{} bearing temperature samples; range {} to {} degC'.format(len(temperatures), min(r['value'] for r in temperatures), max(r['value'] for r in temperatures)), 'evidence_ids':[r['event_id'] for r in temperatures], 'metric':'bearing_temp'})
    if any('stale' in row['quality_flags'] for row in temperatures+states):
        report['gaps'].append('Historical or delayed samples are stale for current-state claims; window observations are historical')
    if any(set(row['quality_flags']) & BLOCKING_FLAGS for row in temperatures+states):
        report['gaps'].append('Some samples have quality flags that limit interpretation')
    report['quality_findings']=detect(temperatures,states)
    affected={event for finding in report['quality_findings'] for event in finding['affected_event_ids']}
    if affected:
        report['gaps'].append('Data-quality candidates affect some measurements; verify before relying on them')
    state_by_time={parse_time(r['source_timestamp']):r for r in states}
    # Require exact one-second event timestamps and six continuous seconds while running.
    # Duplicate timestamps cannot safely support a candidate.
    counts=Counter(parse_time(r['source_timestamp']) for r in temperatures)
    state_counts=Counter(parse_time(r['source_timestamp']) for r in states)
    run=[]
    for row in sorted(temperatures,key=lambda x:parse_time(x['source_timestamp'])):
        ts=parse_time(row['source_timestamp']); state=state_by_time.get(ts)
        valid=(state is not None and state['value']==1 and row['value']>80
               and counts[ts]==1 and state_counts[ts]==1 and row['event_id'] not in affected
               and not ((set(row['quality_flags']) | set(state['quality_flags'])) & BLOCKING_FLAGS))
        if valid and (not run or (ts-parse_time(run[-1]['source_timestamp'])).total_seconds()==1):
            run.append(row)
        elif valid:
            run=[row]
        else:
            run=[]
        if len(run)>=6:
            ids=[r['event_id'] for r in run[-6:]]
            state_ids=[state_by_time[parse_time(r['source_timestamp'])]['event_id'] for r in run[-6:]]
            report['observations'].append({'text':'Six consecutive running samples exceed fictional 80 degC threshold','evidence_ids':ids+state_ids,'rule_version':RULE_VERSION})
            report['hypotheses'].append({'text':'Bearing or measurement chain may need inspection; cause unconfirmed','supporting_evidence_ids':ids+state_ids,'contradicting_evidence_ids':[],'status':'unverified'})
            break
    if not temperatures or not states:
        report['gaps'].append('Insufficient data to assess the temperature and running-state relationship')
    report['gaps'].append('No independent sensor verification or real maintenance history')
    report['recommendations'].append('A qualified engineer should review the source data and applicable site procedures before deciding any action.')
    return report



def main():
    import argparse
    import os
    from industrial_mvp.store import PostgresStore
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--scenario',required=True)
    parser.add_argument('--equipment',required=True)
    parser.add_argument('--start',required=True)
    parser.add_argument('--end',required=True)
    args=parser.parse_args()
    store=PostgresStore(os.getenv('INDUSTRIAL_DSN','postgresql://industrial@127.0.0.1:5432/industrial'))
    try:
        print(json.dumps(build_report(store,args.scenario,args.equipment,args.start,args.end),ensure_ascii=False,indent=2))
    finally:
        store.close()

if __name__ == '__main__': main()
