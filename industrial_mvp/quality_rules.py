"""Versioned toy rules for synthetic examples; findings are candidates, not diagnoses."""
from collections import Counter
from industrial_mvp.contracts import parse_time

VERSION='synthetic-quality-1.0'


def detect(temperatures, states):
    """Detect isolated >30 degC spikes and 8 identical one-second running samples.

    The output references existing event IDs and does not mutate input rows or
    write flags back to the database. Conservative rules are not validated on
    real sensors; unknown/bad source quality cannot establish a clean run.
    """
    t=sorted(temperatures,key=lambda r:parse_time(r['source_timestamp']))
    st={parse_time(r['source_timestamp']):r for r in states}
    tc=Counter(parse_time(r['source_timestamp']) for r in t)
    sc=Counter(parse_time(r['source_timestamp']) for r in states)
    hard={'bad_source_quality','future_timestamp'}
    findings=[]
    for i in range(1,len(t)-1):
        prev,row,nxt=t[i-1:i+2]
        tp,tr,tn=map(lambda x:parse_time(x['source_timestamp']),(prev,row,nxt))
        if ((tr-tp).total_seconds()==1 and (tn-tr).total_seconds()==1
            and tc[tp]==tc[tr]==tc[tn]==1
            and not any(set(x['quality_flags']) & hard for x in (prev,row,nxt))
            and abs(row['value']-prev['value'])>30 and abs(row['value']-nxt['value'])>30
            and abs(prev['value']-nxt['value'])<=5):
            findings.append({'type':'suspect_jump','rule_version':VERSION,
                             'evidence_ids':[prev['event_id'],row['event_id'],nxt['event_id']],
                             'affected_event_ids':[row['event_id']],
                             'description':'Isolated temperature spike; verify the measurement chain and possible process change.'})
    run=[]
    for row in t:
        when=parse_time(row['source_timestamp']); state=st.get(when)
        valid=(state is not None and state['value']==1 and tc[when]==sc[when]==1
               and not ((set(row['quality_flags'])|set(state['quality_flags'])) & hard))
        continuous=bool(run and (when-parse_time(run[-1]['source_timestamp'])).total_seconds()==1 and row['value']==run[-1]['value'])
        run=(run+[row] if continuous else [row]) if valid else []
        if len(run)==8:
            findings.append({'type':'suspect_frozen','rule_version':VERSION,
                             'evidence_ids':[r['event_id'] for r in run]+[st[parse_time(r['source_timestamp'])]['event_id'] for r in run],
                             'affected_event_ids':[r['event_id'] for r in run],
                             'description':'Eight identical temperatures while running; a stable reading alone does not establish sensor failure.'})
        elif len(run)>8:
            # Keep one finding for a continuous identical sequence.
            findings[-1]['evidence_ids'].extend([row['event_id'],state['event_id']])
            findings[-1]['affected_event_ids'].append(row['event_id'])
    return findings
