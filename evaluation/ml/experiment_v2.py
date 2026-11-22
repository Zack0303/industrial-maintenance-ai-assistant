"""Follow-up synthetic experiment: validation-selected features, new held-out seeds."""
import argparse
import hashlib
import json
import platform
from collections import Counter
from pathlib import Path
import joblib
import numpy as np
import scipy
import sklearn
from sklearn.ensemble import IsolationForest
from experiment import FEATURES, ONSET, QUALITY_VERSION, SCENARIOS, SEED, WINDOW, generate_trajectory, windows

VERSION = 'synthetic-iforest-2.0'
# Defined before generating/evaluating the new test; this is a synthetic gate only.
MIN_EVENT_RECALL, MAX_NORMAL_FPR = .8, .1
CANDIDATES = {'temp_mean': (0,), 'vibration_mean': (3,), 'temp_and_vibration': (0,3),
              'all_features': tuple(range(len(FEATURES)))}


def dataset():
    # Disjoint from the first experiment and from each other before windowing.
    groups = {
        'training': [generate_trajectory('train',100+i,'normal') for i in range(30)],
        'calibration': [generate_trajectory('validation',100+i,'normal') for i in range(12)],
        'selection': [generate_trajectory('validation',200+i,s) for i,s in enumerate(s for s in ('normal','high_temp','vibration_shift') for _ in range(6))],
        'test': [generate_trajectory('test',1000+i,s) for i,s in enumerate(s for s in SCENARIOS for _ in range(6))],
    }
    seeds = [t['seed'] for group in groups.values() for t in group]
    ids = [t['trajectory_id'] for group in groups.values() for t in group]
    if len(seeds)!=len(set(seeds)) or len(ids)!=len(set(ids)):
        raise ValueError('overlapping trajectory identities or seeds')
    return groups


def features(rows, columns):
    return [[w['feature_values'][c] for c in columns] for w in rows]


def classify(model, columns, threshold, rows):
    valid = [w for w in rows if w['feature_values'] is not None]
    scores = iter(-model.score_samples(features(valid,columns)) if valid else [])
    result = []
    for w in rows:
        entry = dict(w)
        entry['ml_score'] = None if w['feature_values'] is None else float(next(scores))
        entry['ml_candidate'] = None if entry['ml_score'] is None else bool(entry['ml_score']>threshold)
        result.append(entry)
    return result


def metrics(rows, trajectories, field):
    eligible = [w for w in rows if w['feature_values'] is not None]
    normal = [w for w in eligible if not w['injected_event']]
    abnormal = [w for w in eligible if w['injected_event']]
    events = []
    for t in trajectories:
        if t['scenario'] not in ('high_temp','vibration_shift'): continue
        hits = [w for w in abnormal if w['trajectory_id']==t['trajectory_id'] and w[field]]
        events.append({'trajectory_id':t['trajectory_id'],'scenario':t['scenario'],'detected':bool(hits),
                       'delay_seconds':min((w['end_tick']-ONSET for w in hits),default=None)})
    fp, tp = sum(bool(w[field]) for w in normal), sum(bool(w[field]) for w in abnormal)
    return {'eligible_normal_windows':len(normal),'false_positive_windows':fp,'normal_false_positive_rate':fp/len(normal),
            'eligible_abnormal_windows':len(abnormal),'true_positive_windows':tp,'false_negative_windows':len(abnormal)-tp,
            'events_detected':sum(e['detected'] for e in events),'events_total':len(events),'events':events}


def run(groups):
    sets = {name:[w for t in trajectories for w in windows(t)] for name,trajectories in groups.items()}
    train = [w for w in sets['training'] if w['feature_values'] is not None]
    calibration = [w for w in sets['calibration'] if w['feature_values'] is not None]
    choices, models = [], {}
    for name,columns in CANDIDATES.items():
        model = IsolationForest(n_estimators=100,random_state=SEED,contamination='auto',n_jobs=1)
        model.fit(features(train,columns))
        threshold = float(np.quantile(-model.score_samples(features(calibration,columns)),.95))
        stats = metrics(classify(model,columns,threshold,sets['selection']),groups['selection'],'ml_candidate')
        choices.append({'name':name,'feature_names':[FEATURES[i] for i in columns],'threshold':threshold,'selection_metrics':stats})
        models[name] = model
    viable = [c for c in choices if c['selection_metrics']['normal_false_positive_rate'] <= MAX_NORMAL_FPR]
    # Selection uses only labeled selection trajectories, never held-out test.
    chosen = min(viable,key=lambda c:(-c['selection_metrics']['events_detected'],
                 c['selection_metrics']['normal_false_positive_rate'],len(c['feature_names']),c['name'])) if viable else None
    if chosen is None: raise ValueError('no candidate meets selection false-positive constraint')
    selected = models[chosen['name']]
    test = classify(selected,CANDIDATES[chosen['name']],chosen['threshold'],sets['test'])
    ml, rule = metrics(test,groups['test'],'ml_candidate'), metrics(test,groups['test'],'baseline_candidate')
    unscored = [w for w in test if w['feature_values'] is None]
    gated_safely = all(w['ml_score'] is None and w['ml_candidate'] is None for w in unscored)
    gate = ml['events_detected']/ml['events_total'] >= MIN_EVENT_RECALL and ml['normal_false_positive_rate'] <= MAX_NORMAL_FPR and gated_safely
    breakdown = {}
    for scenario in ('high_temp','vibration_shift'):
        subset = [w for w in test if w['scenario']==scenario and w['feature_values'] is not None]
        breakdown[scenario] = {}
        for label, key in ((False,'before_injection'),(True,'after_injection')):
            group = [w for w in subset if w['injected_event'] == label]
            breakdown[scenario][key] = {'candidate_windows':sum(bool(w['ml_candidate']) for w in group),'windows':len(group)}
    result = {'synthetic':True,'version':VERSION,'seed':SEED,'selected_candidate':chosen['name'],
        'feature_names':chosen['feature_names'],'threshold':chosen['threshold'],
        'threshold_method':'95th percentile of separate normal calibration windows',
        'selection_method':'maximize selection event detections subject to normal window FPR <= 10%; tie by lower FPR, fewer features, name',
        'prospective_synthetic_gate':{'minimum_event_recall':MIN_EVENT_RECALL,'maximum_normal_window_fpr':MAX_NORMAL_FPR,
                                      'quality_gated_windows_unscored':gated_safely,'passed':gate},
        'selection_candidates':choices,'summary':{'rule':rule,'ml':ml},'scenario_breakdown':breakdown,
        'post_hoc_warning':'A temporal hit is not evidence that the model used the injected signal; inspect selected features and per-scenario windows. The aggregate synthetic gate alone does not establish pattern detection or justify integration.',
        'split_counts':{name:len(group) for name,group in groups.items()},'window_counts':{name:len(ws) for name,ws in sets.items()},
        'not_evaluable':len(unscored),'quality_reasons':dict(Counter(reason for w in unscored for reason in w['quality_reasons'])),
        'score_meaning':'negative sklearn score_samples; higher is more unusual, not a probability',
        'window_seconds':WINDOW,'quality_rule_version':QUALITY_VERSION,
        'data_sha256':hashlib.sha256(json.dumps(groups,sort_keys=True,separators=(',',':')).encode()).hexdigest(),
        'versions':{'python':platform.python_version(),'numpy':np.__version__,'scipy':scipy.__version__,'scikit_learn':sklearn.__version__},
        'test_windows_detail':test,
        'limitations':['synthetic generator and labels are shared with the first experiment; new seeds are not independent real-world data',
                       'feature selection is supervised using synthetic anomaly labels; model fitting uses only normal windows',
                       'toy thresholds and quality gate; out-of-distribution conditions not reliably identified',
                       'small number of correlated trajectories; no real-world industrial accuracy',
                       'not a fault probability, fault class, root cause or remaining life',
                       'synthetic gate is not sufficient by itself to integrate with industrial report']}
    return {'model':selected,'feature_indices':CANDIDATES[chosen['name']],'feature_names':chosen['feature_names'],
            'threshold':chosen['threshold'],'model_version':VERSION},result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--data-output',type=Path)
    parser.add_argument('--model-output',type=Path)
    args=parser.parse_args()
    groups=dataset()
    artifact,result=run(groups)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    if args.data_output:
        args.data_output.parent.mkdir(parents=True,exist_ok=True)
        args.data_output.write_text(json.dumps(groups,separators=(',',':'))+'\n')
    if args.model_output:
        args.model_output.parent.mkdir(parents=True,exist_ok=True)
        joblib.dump(artifact,args.model_output,compress=3)
    print(json.dumps({k:result[k] for k in ('selected_candidate','threshold','split_counts','not_evaluable','quality_reasons','prospective_synthetic_gate','summary')},indent=2))

if __name__=='__main__': main()
