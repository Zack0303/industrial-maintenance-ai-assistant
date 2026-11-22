"""Synthetic regime-aware Isolation Forest experiment; not a maintenance system."""
import argparse
import hashlib
import json
import math
import platform
from collections import Counter
from pathlib import Path
import joblib
import numpy as np
import scipy
import sklearn
from sklearn.ensemble import IsolationForest
from experiment import ONSET, QUALITY_VERSION, SCENARIOS, SEED, WINDOW, generate_trajectory, stamp, windows

VERSION='synthetic-iforest-4.0'
CHANNELS={'temperature':0,'vibration':3}
# These are declared synthetic operating bands, fixed before the held-out run.
# Current is an imperfect proxy, not a real industrial operating-mode classifier.
BANDS={'load_model':(5.4,9.4),'demo_like':(9.5,10.5)}
QUANTILE=.975


def generate(split,index,scenario,mode):
    t=generate_trajectory(split,index,scenario)
    t['synthetic_mode']=mode
    if mode=='demo_like':
        for row in t['records']:
            tick=int(row['event_id'].rsplit(':',1)[1])
            load=max(.1,min(1.1,t['load']+.05*math.sin(tick/17)))
            metric=row['metric']
            if metric=='bearing_temp':
                row['value']=round(60+row['value']-(56+13*load),3)
                if scenario=='freeze' and tick>=ONSET: row['value']=60.0
            elif metric=='vibration': row['value']=round(2+row['value']-(1+.7*load),3)
            elif metric=='current': row['value']=round(10+2*(row['value']-(5+4*load)),3)
    return t


def make_data():
    groups={'training':[],'calibration':[],'test':[],'counterfactual':[],'unknown_mode':[]}
    for mode,shift in (('load_model',0),('demo_like',1000)):
        groups['training'] += [generate('train',500+shift+i,'normal',mode) for i in range(40)]
        groups['calibration'] += [generate('validation',1000+shift+i,'normal',mode) for i in range(24)]
        scenarios=[s for s in SCENARIOS for _ in range(12)]
        groups['test'] += [generate('test',5000+shift+i,s,mode) for i,s in enumerate(scenarios)]
        groups['counterfactual'] += [generate('test',5000+shift+i,'normal',mode) for i,s in enumerate(scenarios) if s in ('high_temp','vibration_shift')]
    for i in range(12):
        t=generate('test',8000+i,'normal','unknown')
        t['scenario']='unknown_mode'
        for row in t['records']:
            if row['metric']=='current': row['value']+=7
        groups['unknown_mode'].append(t)
    seeds=[t['seed'] for name,group in groups.items() if name!='counterfactual' for t in group]
    if len(set(seeds)) != len(seeds): raise ValueError('overlapping split seeds')
    pair_by_seed={t['seed']:t for t in groups['counterfactual']}
    for t in groups['test']:
        if t['scenario'] not in ('high_temp','vibration_shift'): continue
        ref=pair_by_seed[t['seed']]
        if t['equipment_id']!=ref['equipment_id'] or t['synthetic_mode']!=ref['synthetic_mode'] or t['load']!=ref['load']:
            raise ValueError('invalid paired context')
        known={(r['metric'],r['source_timestamp']):r for r in ref['records']}
        changed='bearing_temp' if t['scenario']=='high_temp' else 'vibration'
        increase=20 if changed=='bearing_temp' else 1.3
        for r in t['records']:
            normal=known[(r['metric'],r['source_timestamp'])]
            expected=normal['value']+(increase if r['metric']==changed and r['source_timestamp']>=stamp(ONSET) else 0)
            if abs(r['value']-expected)>.0011 or r['quality_flags']!=normal['quality_flags']:
                raise ValueError('paired input differs outside injected signal')
    return groups


def select_mode(current):
    matches=[mode for mode,(low,high) in BANDS.items() if low<=current<=high]
    return matches[0] if len(matches)==1 else None


def score(rows,models,thresholds):
    out=[]
    for row in rows:
        w=dict(row)
        if w['feature_values'] is None:
            w.update({'status':'quality_or_not_running','selected_mode':None,'channel_candidates':None,'channel_scores':None,'ml_candidate':None})
        else:
            mode=select_mode(w['feature_values'][5])
            w.update({'status':'scored' if mode else 'unknown_mode','selected_mode':mode,
                      'channel_candidates':None,'channel_scores':None,'ml_candidate':None})
        out.append(w)
    # Batch each model's calls to avoid hundreds of individual sklearn calls.
    for mode in BANDS:
        subset=[w for w in out if w['selected_mode']==mode]
        if not subset: continue
        all_scores={name:iter(-models[mode][name].score_samples([[w['feature_values'][idx]] for w in subset])) for name,idx in CHANNELS.items()}
        for w in subset:
            w['channel_scores']={name:float(next(values)) for name,values in all_scores.items()}
            w['channel_candidates']={name:w['channel_scores'][name]>thresholds[mode][name] for name in CHANNELS}
            w['ml_candidate']=any(w['channel_candidates'].values())
    return out


def summarize(rows,field):
    eligible=[w for w in rows if w['ml_candidate'] is not None]
    normal=[w for w in eligible if not w['injected_event']]
    anomalous=[w for w in eligible if w['injected_event']]
    return {'normal_windows':len(normal),'normal_candidates':sum(bool(w[field]) for w in normal),
            'anomaly_windows':len(anomalous),'anomaly_candidates':sum(bool(w[field]) for w in anomalous)}


def run(groups):
    # Keep true mode only for evaluation; score() routes from current mean alone.
    windows_by_mode={}
    for name, trajectories in groups.items():
        windows_by_mode[name]=[(t,[w for w in windows(t)]) for t in trajectories]
    models,thresholds={},{}
    for mode in BANDS:
        train=[w for t,ws in windows_by_mode['training'] if t['synthetic_mode']==mode for w in ws if w['feature_values'] is not None]
        calibration=[w for t,ws in windows_by_mode['calibration'] if t['synthetic_mode']==mode for w in ws if w['feature_values'] is not None]
        models[mode],thresholds[mode]={},{}
        for channel,index in CHANNELS.items():
            model=IsolationForest(n_estimators=100,random_state=SEED,n_jobs=1)
            model.fit([[w['feature_values'][index]] for w in train])
            thresholds[mode][channel]=float(np.quantile(-model.score_samples([[w['feature_values'][index]] for w in calibration]),QUANTILE))
            models[mode][channel]=model
    flattened=lambda name:[w for _,ws in windows_by_mode[name] for w in ws]
    test=score(flattened('test'),models,thresholds)
    controls=score(flattened('counterfactual'),models,thresholds)
    unknown=score(flattened('unknown_mode'),models,thresholds)
    control_idx={(w['trajectory_id'].split('-')[1],w['begin_tick']):w for w in controls}
    results={}
    for mode in BANDS:
        results[mode]={}
        for scenario,channel in (('high_temp','temperature'),('vibration_shift','vibration')):
            event_details=[]
            for t in groups['test']:
                if t['synthetic_mode']!=mode or t['scenario']!=scenario: continue
                post=[w for w in test if w['trajectory_id']==t['trajectory_id'] and w['injected_event']]
                comparisons=[]
                for w in post:
                    other=control_idx[(w['trajectory_id'].split('-')[1],w['begin_tick'])]
                    valid=w['ml_candidate'] is not None and other['ml_candidate'] is not None
                    delta=bool(valid and w['channel_candidates'][channel] and not other['channel_candidates'][channel])
                    comparisons.append({'window_start':w['window_start'],'end_tick':w['end_tick'],
                        'status':w['status'],'control_status':other['status'],'paired_channel_candidate':delta,
                        'event_source_ids':w['source_ids'],'control_source_ids':other['source_ids']})
                event_details.append({'trajectory_id':t['trajectory_id'],'paired_detected':any(c['paired_channel_candidate'] for c in comparisons),
                                      'windows':comparisons})
            results[mode][scenario]={'detected_events':sum(e['paired_detected'] for e in event_details),'total_events':len(event_details),'events':event_details}
    missing=[w for w in test if w['status']=='quality_or_not_running']
    unknown_abstained=sum(w['status']=='unknown_mode' for w in unknown)
    normal_summary=summarize(test,'ml_candidate')
    mode_correct=sum(w['selected_mode']==t['synthetic_mode'] for t,ws in windows_by_mode['test'] for w in test if w['trajectory_id']==t['trajectory_id'] and w['selected_mode'] is not None)
    mode_scored=sum(w['selected_mode'] is not None for w in test)
    gate={'per_mode_per_type_paired_event_recall_at_least_80_percent':all(v['detected_events']/v['total_events']>=.8 for x in results.values() for v in x.values()),
          'normal_window_candidate_rate_at_most_10_percent':normal_summary['normal_candidates']/normal_summary['normal_windows']<=.1,
          'quality_windows_not_scored':all(w['ml_candidate'] is None for w in missing),
          'unknown_windows_abstained':unknown_abstained==len(unknown),
          'known_mode_routing_correct_for_scored_windows':mode_correct==mode_scored}
    gate['passed']=all(gate.values())
    result={'synthetic':True,'version':VERSION,'seed':SEED,'channels':CHANNELS,'synthetic_current_bands':BANDS,'thresholds':thresholds,
            'quantile':QUANTILE,'window_seconds':WINDOW,'quality_rule_version':QUALITY_VERSION,
            'split_counts':{k:len(v) for k,v in groups.items()},'window_counts':{k:sum(len(ws) for _,ws in v) for k,v in windows_by_mode.items()},
            'summary':{'ml':normal_summary,'rule':summarize(test,'baseline_candidate')},'paired_by_mode_and_scenario':results,
            'status_counts':dict(Counter(w['status'] for w in test)),'unknown_mode_windows':len(unknown),'unknown_mode_abstentions':unknown_abstained,
            'mode_correct_scored':mode_correct,'mode_scored':mode_scored,'synthetic_gate':gate,'test_windows_detail':test,'unknown_windows_detail':unknown,
            'data_sha256':hashlib.sha256(json.dumps(groups,sort_keys=True,separators=(',',':')).encode()).hexdigest(),
            'versions':{'python':platform.python_version(),'numpy':np.__version__,'scipy':scipy.__version__,'scikit_learn':sklearn.__version__},
            'limitations':['all synthetic modes and assumptions are developer-authored, not real pump physics',
                           'routing uses only mean current, so unseen modes inside a current band can be misrouted',
                           'unknown mode is only detectable outside declared bands; not general OOD detection',
                           'candidate signal and paired synthetic response are not diagnoses or real-world causality',
                           'shared generator and correlated windows do not establish independent industrial accuracy',
                           'passing this synthetic gate alone is not permission to integrate into industrial investigation']}
    return {'version':VERSION,'models':models,'thresholds':thresholds,'synthetic_current_bands':BANDS,'feature_indices':CHANNELS},result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--data-output',type=Path)
    p.add_argument('--model-output',type=Path)
    a=p.parse_args()
    groups=make_data()
    artifact,result=run(groups)
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    if a.data_output:
        a.data_output.parent.mkdir(parents=True,exist_ok=True)
        a.data_output.write_text(json.dumps(groups,separators=(',',':'))+'\n')
    if a.model_output:
        a.model_output.parent.mkdir(parents=True,exist_ok=True)
        joblib.dump(artifact,a.model_output,compress=3)
    print(json.dumps({k:result[k] for k in ('synthetic_current_bands','split_counts','summary','status_counts','unknown_mode_windows','unknown_mode_abstentions','mode_correct_scored','mode_scored','synthetic_gate')},indent=2))
    print('paired events:',{mode:{sc:(v['detected_events'],v['total_events']) for sc,v in modes.items()} for mode,modes in result['paired_by_mode_and_scenario'].items()})

if __name__=='__main__': main()
