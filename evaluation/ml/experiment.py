"""Offline synthetic Isolation Forest experiment; not an industrial model."""
import argparse
import hashlib
import json
import math
import platform
import random
import sys
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import joblib
import numpy as np
import scipy
import sklearn
from sklearn.ensemble import IsolationForest
from industrial_mvp.quality_rules import detect, VERSION as QUALITY_VERSION

MODEL_VERSION = 'synthetic-iforest-1.0'
SEED, WINDOW, LENGTH, ONSET = 20261121, 12, 120, 60
SCENARIOS = ('normal', 'high_temp', 'vibration_shift', 'missing', 'jump', 'freeze', 'bad_quality', 'stopped')
METRICS = ('bearing_temp', 'vibration', 'current', 'run_state')
FEATURES = ('temp_mean', 'temp_range', 'temp_slope', 'vibration_mean', 'vibration_range', 'current_mean', 'current_range')
DEVICES = ('P-101', 'P-102', 'P-103')
BASE_TIME = datetime(2026, 1, 1, tzinfo=timezone.utc)


def stamp(tick):
    return (BASE_TIME + timedelta(seconds=tick)).isoformat().replace('+00:00', 'Z')


def generate_trajectory(split, index, scenario):
    # Assign distinct seeds and trajectory identities before creating windows.
    seed = SEED + {'train': 10000, 'validation': 20000, 'test': 30000}[split] + index
    rng = random.Random(seed)
    device = DEVICES[index % len(DEVICES)]
    tid = '{}-{:03d}-{}'.format(split, index, scenario)
    load = rng.uniform(0.2, 1.0)
    rows = []
    for tick in range(LENGTH):
        current_load = max(0.1, min(1.1, load + 0.05 * math.sin(tick / 17)))
        vals = {'bearing_temp': 56 + 13 * current_load + rng.gauss(0, .22),
                'vibration': 1 + .7 * current_load + rng.gauss(0, .035),
                'current': 5 + 4 * current_load + rng.gauss(0, .08), 'run_state': 1}
        if tick >= ONSET:
            if scenario == 'high_temp': vals['bearing_temp'] += 20
            if scenario == 'vibration_shift': vals['vibration'] += 1.3
            if scenario == 'jump' and tick % WINDOW == 5: vals['bearing_temp'] += 45
            if scenario == 'freeze': vals['bearing_temp'] = 65.0
            if scenario == 'stopped': vals['run_state'] = 0
        for metric in METRICS:
            if tick >= ONSET and scenario == 'missing' and tick % WINDOW in (3, 8) and metric == 'bearing_temp': continue
            flags = ['bad_source_quality'] if scenario == 'bad_quality' and tick >= ONSET and metric == 'bearing_temp' else []
            rows.append({'event_id': '{}:{}:{:03d}'.format(tid, metric, tick), 'source_timestamp': stamp(tick),
                         'metric': metric, 'value': round(vals[metric], 3),
                         'unit': {'bearing_temp':'degC','vibration':'mm/s','current':'A','run_state':'1'}[metric],
                         'quality_flags': flags, 'synthetic': True})
    return {'trajectory_id':tid, 'split':split, 'seed':seed, 'equipment_id':device,
            'scenario':scenario, 'load':round(load,6), 'injection_start_tick':ONSET if scenario != 'normal' else None, 'records':rows}


def make_trajectories():
    return ([generate_trajectory('train',i,'normal') for i in range(18)] +
            [generate_trajectory('validation',i,'normal') for i in range(9)] +
            [generate_trajectory('test',i,s) for i,s in enumerate(s for s in SCENARIOS for _ in range(3))])


def windows(trajectory):
    for begin in range(0,LENGTH,WINDOW):
        start,end = stamp(begin),stamp(begin+WINDOW)
        rows = [r for r in trajectory['records'] if start <= r['source_timestamp'] < end]
        series = {m:sorted((r for r in rows if r['metric']==m), key=lambda r:r['source_timestamp']) for m in METRICS}
        reasons = []
        if any(len(series[m]) != WINDOW or len({r['source_timestamp'] for r in series[m]}) != WINDOW for m in METRICS): reasons.append('missing_or_duplicate_samples')
        if any(r['quality_flags'] for r in rows): reasons.append('source_quality')
        if len(series['run_state']) != WINDOW or any(r['value'] != 1 for r in series['run_state']): reasons.append('not_running')
        reasons.extend(sorted({x['type'] for x in detect(series['bearing_temp'],series['run_state'])}))
        features = baseline = None
        if not reasons:
            t,v,c = ([r['value'] for r in series[m]] for m in METRICS[:3])
            features = [np.mean(t),max(t)-min(t),t[-1]-t[0],np.mean(v),max(v)-min(v),np.mean(c),max(c)-min(c)]
            baseline = any(all(x>80 for x in t[i:i+6]) for i in range(WINDOW-5))
        yield {'trajectory_id':trajectory['trajectory_id'],'split':trajectory['split'],'equipment_id':trajectory['equipment_id'],
               'scenario':trajectory['scenario'],'window_start':start,'window_end_exclusive':end,
               'begin_tick':begin,'end_tick':begin+WINDOW,'source_ids':[r['event_id'] for r in rows],
               'injected_event':trajectory['scenario'] in ('high_temp','vibration_shift') and begin>=ONSET,
               'quality_reasons':reasons,'feature_values':[float(x) for x in features] if features is not None else None,
               'baseline_candidate':baseline}


def evaluate(trajectories):
    all_windows = [w for t in trajectories for w in windows(t)]
    train = [w for w in all_windows if w['split']=='train' and w['feature_values'] is not None]
    validation = [w for w in all_windows if w['split']=='validation' and w['feature_values'] is not None]
    model = IsolationForest(n_estimators=100,random_state=SEED,contamination='auto',n_jobs=1)
    model.fit([w['feature_values'] for w in train])
    threshold = float(np.quantile(-model.score_samples([w['feature_values'] for w in validation]),.95))
    cases = []
    test_evaluable = [w for w in all_windows if w['split']=='test' and w['feature_values'] is not None]
    scores = iter(-model.score_samples([w['feature_values'] for w in test_evaluable]))
    for w in all_windows:
        if w['split'] != 'test': continue
        if w['feature_values'] is None: w.update({'ml_score':None,'ml_candidate':None})
        else:
            w['ml_score'] = float(next(scores))
            w['ml_candidate'] = bool(w['ml_score']>threshold)
        cases.append(w)
    eligible = [w for w in cases if w['feature_values'] is not None]
    normal = [w for w in eligible if not w['injected_event']]
    abnormal = [w for w in eligible if w['injected_event']]
    summary = {}
    for name,field in (('rule','baseline_candidate'),('ml','ml_candidate')):
        tp,fp = sum(bool(w[field]) for w in abnormal),sum(bool(w[field]) for w in normal)
        events = []
        for t in trajectories:
            if t['split']!='test' or t['scenario'] not in ('high_temp','vibration_shift'): continue
            hits = [w for w in abnormal if w['trajectory_id']==t['trajectory_id'] and w[field]]
            events.append({'trajectory_id':t['trajectory_id'],'scenario':t['scenario'],'detected':bool(hits),
                           'delay_seconds':min((w['end_tick']-ONSET for w in hits),default=None)})
        summary[name] = {'eligible_anomaly_windows':len(abnormal),'true_positive_windows':tp,'false_negative_windows':len(abnormal)-tp,
                         'eligible_normal_windows':len(normal),'false_positive_windows':fp,'normal_false_positive_rate':fp/len(normal),
                         'events':events,'events_detected':sum(x['detected'] for x in events)}
    return model, {'synthetic':True,'model_version':MODEL_VERSION,'feature_version':'window-features-1.0',
        'quality_rule_version':QUALITY_VERSION,'seed':SEED,'window_seconds':WINDOW,'trajectory_seconds':LENGTH,
        'feature_names':list(FEATURES),'model_parameters':model.get_params(),'threshold':threshold,
        'threshold_method':'95th percentile of normal validation window anomaly scores; candidate if strictly greater',
        'score_meaning':'negative sklearn score_samples; higher is more unusual; not a probability',
        'split_counts':dict(Counter(t['split'] for t in trajectories)),'train_windows':len(train),'validation_windows':len(validation),
        'test_windows':len(cases),'not_evaluable':sum(w['feature_values'] is None for w in cases),
        'quality_reasons':dict(Counter(reason for w in cases for reason in w['quality_reasons'])),
        'versions':{'python':platform.python_version(),'numpy':np.__version__,'scipy':scipy.__version__,'scikit_learn':sklearn.__version__},
        'data_sha256':hashlib.sha256(json.dumps(trajectories,sort_keys=True,separators=(',',':')).encode()).hexdigest(),
        'summary':summary,'test_windows_detail':cases,
        'limitations':['self-authored simulation; no actual pump physics or independent validation',
                       'quality gate uses toy rules and requires all four measurements while running',
                       'window metrics are not independent observations; event count is only six',
                       'not a failure probability, root cause, fault classifier or remaining life forecast',
                       'model is experimental and not connected to the industrial report']}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--data-output',type=Path,help='optional generated synthetic trajectories for audit')
    p.add_argument('--model-output',type=Path,help='optional trusted local model artifact; never load untrusted joblib files')
    args=p.parse_args()
    trajectories=make_trajectories()
    model,result=evaluate(trajectories)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n')
    if args.data_output:
        args.data_output.parent.mkdir(parents=True,exist_ok=True)
        args.data_output.write_text(json.dumps(trajectories,separators=(',',':'))+'\n')
    if args.model_output:
        args.model_output.parent.mkdir(parents=True,exist_ok=True)
        joblib.dump({'model':model,'threshold':result['threshold'],'feature_names':FEATURES,'model_version':MODEL_VERSION}, args.model_output, compress=3)
    print(json.dumps({k:result[k] for k in ('threshold','split_counts','train_windows','validation_windows','test_windows','not_evaluable','quality_reasons','summary')},indent=2))
    return 0

if __name__=='__main__':
    raise SystemExit(main())
