"""Simple live synthetic pump alarm; current window only, no notifications or writes."""
from datetime import datetime, timedelta, timezone
from industrial_mvp.contracts import DEVICES, parse_time
from industrial_mvp.investigation import _validate_series
from industrial_mvp.quality_rules import detect

SCENARIO='live-alarm-v1'
RULE_VERSION='synthetic-live-temp-1.0'
THRESHOLD=80.0
DURATION=6
MAX_AGE_SECONDS=3
BLOCKING={'bad_source_quality','future_timestamp','stale','suspect_jump','suspect_frozen'}


def evaluate_alarm(equipment, temperature, states, now):
    """Evaluate the latest six consecutive 1s pairs; never turn missing data into normal."""
    if equipment not in DEVICES or not isinstance(now,datetime) or now.tzinfo is None or now.utcoffset() is None:
        raise ValueError('known equipment and timezone-aware now required')
    now=now.astimezone(timezone.utc).replace(microsecond=0)
    result={'synthetic':True,'scenario_id':SCENARIO,'equipment_id':equipment,'evaluated_at':now.isoformat(),
            'rule_version':RULE_VERSION,'threshold':THRESHOLD,'unit':'degC','duration_seconds':DURATION,
            'status':'insufficient','reason':None,'evidence_ids':[],'evidence_records':[],'quality_findings':[]}
    try:
        a,b=parse_time(temperature['window_start']),parse_time(temperature['window_end_exclusive'])
        if a!=parse_time(states['window_start']) or b!=parse_time(states['window_end_exclusive']):
            raise ValueError('window mismatch')
        _validate_series(temperature,SCENARIO,equipment,'bearing_temp',a,b)
        _validate_series(states,SCENARIO,equipment,'run_state',a,b)
        if temperature.get('truncated') is not False or states.get('truncated') is not False:
            raise ValueError('truncated or unknown query result')
        t=temperature['records'];s=states['records']
        result['quality_findings']=detect(t,s)
        if not t or not s:
            result['reason']='no_temperature_or_state_data';return result
        temp_by_time={parse_time(r['source_timestamp']):r for r in t}
        state_by_time={parse_time(r['source_timestamp']):r for r in s}
        if len(temp_by_time)!=len(t) or len(state_by_time)!=len(s):
            result['reason']='duplicate_sample_times';return result
        latest=min(max(temp_by_time),max(state_by_time))
        age=(now-latest).total_seconds()
        result['latest_sample_at']=latest.isoformat()
        if age<0 or age>MAX_AGE_SECONDS:
            result['reason']='data_not_fresh';return result
        expected=[latest-timedelta(seconds=i) for i in reversed(range(DURATION))]
        if not all(ts in temp_by_time and ts in state_by_time for ts in expected):
            result['reason']='missing_consecutive_samples';return result
        temperatures=[temp_by_time[ts] for ts in expected]
        run_states=[state_by_time[ts] for ts in expected]
        affected={event for finding in result['quality_findings'] for event in finding['affected_event_ids']}
        result['evidence_ids']=[r['event_id'] for r in temperatures+run_states]
        result['evidence_records']=[{k:r.get(k) for k in ('event_id','source_timestamp','value','unit','quality_flags','delivery_id','source','source_point')} for r in temperatures+run_states]
        result['latest_temperature']=temperatures[-1]['value']
        result['window_start']=expected[0].isoformat()
        result['window_end_exclusive']=(latest+timedelta(seconds=1)).isoformat()
        if any(set(row['quality_flags']) & BLOCKING or row['event_id'] in affected for row in temperatures+run_states):
            result['reason']='quality_problem_affects_window';return result
        if any(row['value']!=1 for row in run_states):
            result['status']='not_running';result['reason']='not_running_for_full_window';return result
        if all(row['value']>THRESHOLD for row in temperatures):
            result['status']='active';result['reason']='six_consecutive_running_samples_over_threshold'
        else:
            result['status']='no_alarm';result['reason']='threshold_not_met_for_full_window'
        return result
    except (KeyError,TypeError,ValueError):
        result['reason']='invalid_or_inconsistent_data';return result


def read_alarm(store,equipment,now=None):
    """Query a bounded recent synthetic window, returning a data problem on failure."""
    now=(now or datetime.now(timezone.utc)).astimezone(timezone.utc).replace(microsecond=0)
    a=(now-timedelta(seconds=12)).isoformat();b=(now+timedelta(seconds=1)).isoformat()
    try:
        t=store.query(SCENARIO,equipment,'bearing_temp',a,b,100)
        s=store.query(SCENARIO,equipment,'run_state',a,b,100)
        return evaluate_alarm(equipment,t,s,now)
    except Exception:
        return {'synthetic':True,'scenario_id':SCENARIO,'equipment_id':equipment,'evaluated_at':now.isoformat(),
                'rule_version':RULE_VERSION,'status':'unavailable','reason':'data_query_failed','evidence_ids':[],'quality_findings':[]}
