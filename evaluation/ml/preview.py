"""Experimental, local-only preview for one synthetic 12-second pump window.

Does not read or write the industrial database, report, or work orders.
Rejects out-of-scope inputs before loading the pinned local model.
"""
import argparse
import hashlib
import json
import math
import statistics
import sys
from datetime import timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from industrial_mvp.contracts import DEVICES, parse_time
from industrial_mvp.quality_rules import detect, VERSION as QUALITY_VERSION

HERE = Path(__file__).resolve().parent
MODEL = HERE / 'results' / '2026-11-21-model-v3.joblib'
MANIFEST = HERE / 'preview-manifest.json'
POINTS = {'bearing_temp':'degC', 'vibration_rms':'mm/s', 'motor_current':'A', 'run_state':'1'}
MODEL_VERSION = 'synthetic-iforest-3.0'


def preview(payload):
    result={'synthetic':True, 'model_version':MODEL_VERSION, 'quality_rule_version':QUALITY_VERSION,
            'status':'not_evaluable', 'candidate':None, 'channel_candidates':None,
            'channel_scores':None, 'evidence_ids':[], 'evidence_records':[], 'reasons':[],
            'scope_notice':'Synthetic experiment only; current-range check cannot establish that an operating condition is in distribution. Not a diagnosis or failure probability.'}
    try:
        if payload.get('synthetic') is not True or payload.get('equipment_id') not in DEVICES:
            raise ValueError('known synthetic equipment required')
        scenario=payload.get('scenario_id')
        if not isinstance(scenario,str) or not scenario or len(scenario)>128:
            raise ValueError('scenario required')
        a,b=parse_time(payload['window_start']),parse_time(payload['window_end_exclusive'])
        if b-a != timedelta(seconds=12): raise ValueError('exactly 12 seconds required')
        result.update({'scenario_id':scenario,'equipment_id':payload['equipment_id'],
                       'window_start':a.isoformat(),'window_end_exclusive':b.isoformat()})
        records=payload['records']
        if not isinstance(records,list) or len(records)!=48:
            raise ValueError('requires exactly 12 samples for each of four measurements')
        series={point:[] for point in POINTS}
        ids=set()
        for row in records:
            if not isinstance(row,dict) or row.get('synthetic') is not True or row.get('equipment_id')!=payload['equipment_id'] or row.get('scenario_id')!=scenario:
                raise ValueError('record device, scenario or synthetic context mismatch')
            metric=row.get('metric')
            if metric not in POINTS or row.get('unit')!=POINTS[metric]: raise ValueError('unknown metric or unit')
            if not all(isinstance(row.get(k),str) and row[k] for k in ('source','source_point')):
                raise ValueError('source provenance required')
            event=row.get('event_id')
            if not isinstance(event,str) or not event or event in ids: raise ValueError('missing or duplicate evidence ID')
            ids.add(event)
            timestamp=parse_time(row['source_timestamp'])
            if not a<=timestamp<b: raise ValueError('record outside selected window')
            value=row.get('value')
            if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value): raise ValueError('invalid value')
            if metric=='run_state' and value not in (0,1): raise ValueError('invalid run state')
            flags=row.get('quality_flags')
            if not isinstance(flags,list) or not all(isinstance(flag,str) for flag in flags): raise ValueError('invalid quality flags')
            series[metric].append(row)
        expected={a+timedelta(seconds=i) for i in range(12)}
        for metric,rows in series.items():
            if len(rows)!=12 or {parse_time(r['source_timestamp']) for r in rows}!=expected:
                raise ValueError('missing or duplicated timestamps for '+metric)
            rows.sort(key=lambda r:parse_time(r['source_timestamp']))
        result['evidence_ids']=sorted(ids)
        result['evidence_records']=[{k:r.get(k) for k in ('event_id','metric','source_timestamp','value','unit','quality_flags','source','source_point','delivery_id')} for r in records]
        reasons=[]
        if any(r['value'] != 1 for r in series['run_state']): reasons.append('equipment_not_running_for_full_window')
        if any(set(r['quality_flags'])-{'stale'} for r in records): reasons.append('data_quality_flags')
        findings=detect(series['bearing_temp'],series['run_state'])
        reasons.extend(sorted({f['type'] for f in findings}))
        if reasons:
            result['reasons']=reasons
            return result
        manifest=json.loads(MANIFEST.read_text(encoding='utf-8'))
        if manifest['model_version'] != MODEL_VERSION: raise ValueError('manifest version mismatch')
        current=statistics.mean(r['value'] for r in series['motor_current'])
        low,high=manifest['current_mean_training_min'],manifest['current_mean_training_max']
        result['current_mean']=current
        result['current_training_range']=[low,high]
        if not low <= current <= high:
            result['status']='out_of_scope'
            result['reasons']=['mean_motor_current_outside_synthetic_training_range']
            return result
        if hashlib.sha256(MODEL.read_bytes()).hexdigest()!=manifest['model_sha256']:
            raise ValueError('local model file does not match pinned manifest')
        import joblib
        artifact=joblib.load(MODEL)
        if artifact.get('version')!=MODEL_VERSION or set(artifact.get('models',{}))!={'temperature','vibration'}:
            raise ValueError('unexpected model artifact')
        means={'temperature':statistics.mean(r['value'] for r in series['bearing_temp']),
               'vibration':statistics.mean(r['value'] for r in series['vibration_rms'])}
        scores={name:float(-artifact['models'][name].score_samples([[value]])[0]) for name,value in means.items()}
        candidates={name:scores[name]>artifact['thresholds'][name] for name in means}
        result.update({'status':'scored','channel_scores':scores,'channel_candidates':candidates,
                       'candidate':any(candidates.values()),'thresholds':artifact['thresholds'],
                       'reasons':['research_preview_not_industrial_report']})
        return result
    except ImportError:
        result['status']='model_unavailable'
        result['reasons']=['optional_ml_dependencies_missing']
    except (KeyError,TypeError,ValueError,OSError,OverflowError):
        result['status']='invalid_or_unavailable'
        result['reasons']=['invalid_input_or_local_model_unavailable']
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input',type=Path,required=True,help='synthetic normalized 12-second window JSON')
    parser.add_argument('--output',type=Path,help='optional output JSON')
    args=parser.parse_args()
    if args.input.stat().st_size > 1_000_000: raise ValueError('input too large')
    payload=json.loads(args.input.read_text(encoding='utf-8'))
    result=preview(payload)
    text=json.dumps(result,indent=2,ensure_ascii=False)+'\n'
    if args.output: args.output.write_text(text,encoding='utf-8')
    else: print(text,end='')

if __name__=='__main__': main()
