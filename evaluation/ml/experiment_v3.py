"""Synthetic per-signal Isolation Forest with paired counterfactual evaluation."""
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

VERSION='synthetic-iforest-3.0'
CHANNELS={'temperature':0,'vibration':3}
QUANTILE=.975  # Per-channel threshold; fixed before the new test.


def make_data():
    groups={
        'training':[generate_trajectory('train',300+i,'normal') for i in range(36)],
        'calibration':[generate_trajectory('validation',400+i,'normal') for i in range(24)],
        'test':[generate_trajectory('test',2000+i,s) for i,s in enumerate(s for s in SCENARIOS for _ in range(12))],
        # Same seed/noise/load as each anomaly, but no injected fault.
        'counterfactual':[generate_trajectory('test',2000+i,'normal') for i,s in enumerate(s for s in SCENARIOS for _ in range(12)) if s in ('high_temp','vibration_shift')],
        'ood_high_load':[generate_trajectory('test',3000+i,'normal') for i in range(12)],
    }
    for trajectory in groups['ood_high_load']:
        trajectory['scenario']='ood_high_load'
        for row in trajectory['records']:
            if row['metric']=='bearing_temp': row['value']+=12
            if row['metric']=='vibration': row['value']+=.8
            if row['metric']=='current': row['value']+=3.5
    main_ids=[t['seed'] for name,group in groups.items() if name!='counterfactual' for t in group]
    if len(main_ids)!=len(set(main_ids)): raise ValueError('split seed overlap')
    # A paired comparison is meaningful only if load, random noise and all
    # non-injected measurements are identical at every time point.
    normal_by_seed={t['seed']:t for t in groups['counterfactual']}
    for t in groups['test']:
        if t['scenario'] not in ('high_temp','vibration_shift'): continue
        normal=normal_by_seed[t['seed']]
        if t['equipment_id'] != normal['equipment_id'] or t['load'] != normal['load']:
            raise ValueError('counterfactual equipment/load mismatch')
        ref={(r['metric'],r['source_timestamp']):r for r in normal['records']}
        changed='bearing_temp' if t['scenario']=='high_temp' else 'vibration'
        increment=20 if t['scenario']=='high_temp' else 1.3
        for r in t['records']:
            source=ref[(r['metric'],r['source_timestamp'])]
            after=r['source_timestamp'] >= stamp_for_onset()
            expected=source['value'] + (increment if after and r['metric']==changed else 0)
            if abs(r['value']-expected)>0.0011 or r['quality_flags']!=source['quality_flags']:
                raise ValueError('counterfactual contains unrelated changes')
    return groups


def stamp_for_onset():
    from experiment import stamp
    return stamp(ONSET)


def score(rows, models, thresholds):
    eligible=[w for w in rows if w['feature_values'] is not None]
    all_scores={name:iter(-models[name].score_samples([[w['feature_values'][index]] for w in eligible]))
                for name,index in CHANNELS.items()}
    out=[]
    for row in rows:
        w=dict(row)
        if w['feature_values'] is None:
            w['channel_scores']=w['channel_candidates']=w['ml_candidate']=None
        else:
            w['channel_scores']={name:float(next(values)) for name,values in all_scores.items()}
            w['channel_candidates']={name:w['channel_scores'][name]>thresholds[name] for name in CHANNELS}
            w['ml_candidate']=any(w['channel_candidates'].values())
        out.append(w)
    return out


def summarize(rows, field):
    usable=[w for w in rows if w['feature_values'] is not None]
    normal=[w for w in usable if not w['injected_event']]
    anomaly=[w for w in usable if w['injected_event']]
    return {'normal_windows':len(normal),'normal_candidates':sum(bool(w[field]) for w in normal),
            'abnormal_windows':len(anomaly),'abnormal_candidates':sum(bool(w[field]) for w in anomaly)}


def run(groups):
    sets={name:[w for t in trajectories for w in windows(t)] for name,trajectories in groups.items()}
    train=[w for w in sets['training'] if w['feature_values'] is not None]
    calibration=[w for w in sets['calibration'] if w['feature_values'] is not None]
    models,thresholds={},{}
    for name,index in CHANNELS.items():
        model=IsolationForest(n_estimators=100,random_state=SEED,contamination='auto',n_jobs=1)
        model.fit([[w['feature_values'][index]] for w in train])
        thresholds[name]=float(np.quantile(-model.score_samples([[w['feature_values'][index]] for w in calibration]),QUANTILE))
        models[name]=model
    test=score(sets['test'],models,thresholds)
    counter=score(sets['counterfactual'],models,thresholds)
    ood=score(sets['ood_high_load'],models,thresholds)
    # Trajectory indexes encode the same seed and equipment for each pair.
    counter_by_index={(w['trajectory_id'].split('-')[1],w['begin_tick']):w for w in counter}
    by_scenario={}
    for scenario,channel in (('high_temp','temperature'),('vibration_shift','vibration')):
        events=[]
        for trajectory in groups['test']:
            if trajectory['scenario']!=scenario: continue
            post=[w for w in test if w['trajectory_id']==trajectory['trajectory_id'] and w['injected_event'] and w['feature_values'] is not None]
            differences=[]
            for w in post:
                paired=counter_by_index[(w['trajectory_id'].split('-')[1],w['begin_tick'])]
                if paired['feature_values'] is None: raise ValueError('counterfactual not evaluable')
                differences.append({'window_start':w['window_start'],'end_tick':w['end_tick'],
                                    'anomaly_candidate':w['channel_candidates'][channel],
                                    'counterfactual_candidate':paired['channel_candidates'][channel],
                                    'score_change':w['channel_scores'][channel]-paired['channel_scores'][channel],
                                    'source_ids':w['source_ids'],'counterfactual_source_ids':paired['source_ids']})
            attributable=[p for p in differences if p['anomaly_candidate'] and not p['counterfactual_candidate']]
            events.append({'trajectory_id':trajectory['trajectory_id'],'matched_channel':channel,
                           'paired_contrast_detected':bool(attributable),
                           'first_difference_delay_seconds':min((p['end_tick']-ONSET for p in attributable),default=None),
                           'windows':differences})
        by_scenario[scenario]={'paired_events_detected':sum(e['paired_contrast_detected'] for e in events),
                               'events_total':len(events),'events':events}
    summaries={'rule':summarize(test,'baseline_candidate'),'ml':summarize(test,'ml_candidate')}
    unscored=[w for w in test if w['feature_values'] is None]
    ood_eligible=[w for w in ood if w['ml_candidate'] is not None]
    gate={'minimum_per_type_paired_event_recall':.8,'maximum_normal_window_fpr':.1,
          'per_type_paired_recall_pass':all(x['paired_events_detected']/x['events_total']>=.8 for x in by_scenario.values()),
          'normal_window_fpr_pass':summaries['ml']['normal_candidates']/summaries['ml']['normal_windows']<=.1,
          'quality_gated_windows_unscored':all(w['ml_candidate'] is None for w in unscored)}
    gate['passed']=all(gate[k] for k in ('per_type_paired_recall_pass','normal_window_fpr_pass','quality_gated_windows_unscored'))
    result={'synthetic':True,'version':VERSION,'seed':SEED,'feature_names':[FEATURES[i] for i in CHANNELS.values()],
        'thresholds':thresholds,'calibration_quantile_per_channel':QUANTILE,'window_seconds':WINDOW,'quality_rule_version':QUALITY_VERSION,
        'split_counts':{k:len(v) for k,v in groups.items()},'window_counts':{k:len(v) for k,v in sets.items()},
        'summary':summaries,'paired_by_scenario':by_scenario,'not_evaluable':len(unscored),
        'quality_reasons':dict(Counter(r for w in unscored for r in w['quality_reasons'])),
        'ood_high_load':{'windows':len(ood_eligible),'candidates':sum(bool(w['ml_candidate']) for w in ood_eligible),
                         'description':'Artificial shifted normal condition; not real pump physics. Model cannot determine whether an unseen condition is a defect.'},
        'prospective_synthetic_gate':gate,'test_windows_detail':test,'ood_windows_detail':ood,
        'versions':{'python':platform.python_version(),'numpy':np.__version__,'scipy':scipy.__version__,'scikit_learn':sklearn.__version__},
        'data_sha256':hashlib.sha256(json.dumps(groups,sort_keys=True,separators=(',',':')).encode()).hexdigest(),
        'limitations':['models independently inspect synthetic temperature and vibration; outputs are candidates not fault classifications',
          'paired controls isolate injected synthetic changes only; not causal proof on real equipment',
          'all splits share a developer-authored generator; new seeds are not independent industrial data',
          'quality and out-of-distribution checks are incomplete; shifted normal load may cause false alarms',
          'not a fault probability, confirmed cause, remaining life or autonomous maintenance action',
          'synthetic gate alone is insufficient for industrial report integration']}
    return {'models':models,'thresholds':thresholds,'feature_indices':CHANNELS,'version':VERSION},result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--data-output',type=Path)
    p.add_argument('--model-output',type=Path)
    args=p.parse_args()
    groups=make_data()
    artifact,result=run(groups)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    if args.data_output:
        args.data_output.parent.mkdir(parents=True,exist_ok=True)
        args.data_output.write_text(json.dumps(groups,separators=(',',':'))+'\n')
    if args.model_output:
        args.model_output.parent.mkdir(parents=True,exist_ok=True)
        joblib.dump(artifact,args.model_output,compress=3)
    print(json.dumps({k:result[k] for k in ('thresholds','split_counts','not_evaluable','summary','ood_high_load','prospective_synthetic_gate')},indent=2))
    print('paired event counts:',{k:(v['paired_events_detected'],v['events_total']) for k,v in result['paired_by_scenario'].items()})

if __name__=='__main__': main()
