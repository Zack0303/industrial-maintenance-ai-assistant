"""Persist synthetic alarm episodes; missing data never implies recovery."""
import json
from datetime import timedelta
from industrial_mvp.contracts import DEVICES, parse_time
from industrial_mvp.monitor import SCENARIO, RULE_VERSION

class AlarmService:
    def __init__(self, dsn):
        import psycopg
        self.connection=psycopg.connect(dsn, autocommit=True)

    def close(self): self.connection.close()

    def record(self, result):
        device=result['equipment_id']; status=result['status']
        if device not in DEVICES or result['scenario_id'] != SCENARIO or result['rule_version'] != RULE_VERSION:
            raise ValueError('invalid synthetic alarm context')
        if status not in ('active','no_alarm','not_running','insufficient','unavailable'):
            raise ValueError('invalid monitor status')
        with self.connection.transaction():
            with self.connection.cursor() as c:
                c.execute('SELECT pg_advisory_xact_lock(hashtext(%s))',('synthetic-alarm:'+device,))
                c.execute('''INSERT INTO industrial.synthetic_monitor_status (equipment_id,status,reason,checked_at,quality_findings)
                    VALUES (%s,%s,%s,%s,%s::jsonb) ON CONFLICT (equipment_id) DO UPDATE SET
                    status=excluded.status,reason=excluded.reason,checked_at=excluded.checked_at,quality_findings=excluded.quality_findings''',
                    (device,status,result.get('reason'),result['evaluated_at'],json.dumps(result.get('quality_findings',[]))))
                c.execute("SELECT alarm_id FROM industrial.synthetic_alarms WHERE scenario_id=%s AND equipment_id=%s AND rule_version=%s AND condition_status='active' FOR UPDATE",(SCENARIO,device,RULE_VERSION))
                row=c.fetchone()
                if status=='active':
                    start=parse_time(result['window_start'])-timedelta(seconds=5)
                    end=parse_time(result['window_end_exclusive'])
                    evidence=json.dumps(result['evidence_records'])
                    if row:
                        c.execute("UPDATE industrial.synthetic_alarms SET window_end_exclusive=LEAST(GREATEST(window_end_exclusive,%s),window_start + interval '2 minutes') WHERE alarm_id=%s",(end,row[0]))
                    else:
                        c.execute('''INSERT INTO industrial.synthetic_alarms (scenario_id,equipment_id,rule_version,condition_status,triggered_at,window_start,window_end_exclusive,evidence)
                            VALUES (%s,%s,%s,'active',%s,%s,%s,%s::jsonb)''',(SCENARIO,device,RULE_VERSION,result['evaluated_at'],start,end,evidence))
                elif status=='no_alarm' and row:
                    # Only fresh, usable readings can establish recovery. Preserve trigger evidence.
                    c.execute("UPDATE industrial.synthetic_alarms SET condition_status='recovered',recovered_at=%s,window_end_exclusive=LEAST(GREATEST(window_end_exclusive,%s),window_start + interval '2 minutes') WHERE alarm_id=%s",(result['evaluated_at'],result['window_end_exclusive'],row[0]))

    def list_alarms(self, limit=100):
        with self.connection.cursor() as c:
            c.execute('''SELECT alarm_id,scenario_id,equipment_id,rule_version,condition_status,review_status,
                triggered_at,recovered_at,window_start,window_end_exclusive,evidence,acknowledged_by,acknowledged_at
                FROM industrial.synthetic_alarms ORDER BY triggered_at DESC,alarm_id DESC LIMIT %s''',(limit,))
            names=[x.name for x in c.description]
            return [dict(zip(names,row)) for row in c.fetchall()]

    def statuses(self):
        with self.connection.cursor() as c:
            c.execute('SELECT equipment_id,status,reason,checked_at,quality_findings FROM industrial.synthetic_monitor_status ORDER BY equipment_id')
            names=[x.name for x in c.description]
            return [dict(zip(names,row)) for row in c.fetchall()]

    def acknowledge(self, alarm_id, reviewer):
        if not isinstance(reviewer,str) or not reviewer.strip() or len(reviewer)>100: raise ValueError('simulated reviewer required')
        with self.connection.cursor() as c:
            c.execute("UPDATE industrial.synthetic_alarms SET review_status='acknowledged',acknowledged_by=%s,acknowledged_at=now() WHERE alarm_id=%s AND review_status='pending' RETURNING alarm_id",(reviewer.strip(),alarm_id))
            return c.fetchone() is not None
