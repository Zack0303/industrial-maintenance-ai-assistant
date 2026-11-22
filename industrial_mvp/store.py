"""PostgreSQL storage: one transaction retains every delivery and applies idempotency."""
import hashlib
import json
from datetime import datetime, timezone
from industrial_mvp.contracts import InvalidRecord, normalize, validate_window

class PostgresStore:
    def __init__(self, dsn):
        import psycopg
        self.connection = psycopg.connect(dsn)

    def close(self):
        self.connection.close()

    def ingest(self, raw, source, source_point, received_at=None):
        received_at = received_at or datetime.now(timezone.utc).isoformat()
        record = None
        try:
            payload = json.loads(raw)
            record = normalize(payload, source, source_point, received_at)
            if source == 'opcua':
                code = payload.get('_opcua_status')
                if isinstance(code, bool) or not isinstance(code, int) or not 0 <= code <= 0xffffffff:
                    raise InvalidRecord('invalid OPC UA source status')
                if code & 0xc0000000:
                    record['quality_flags'].append('bad_source_quality')
            if source == 'mqtt-topic-mismatch':
                raise InvalidRecord('MQTT topic does not match device and metric')
            # Ignore JSON formatting and transport details, but include all wire fields.
            digest = hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()
            status, reason = 'accepted', None
        except (ValueError, TypeError, UnicodeDecodeError, InvalidRecord) as exc:
            record = None
            status, reason = 'quarantined', str(exc)[:500]
        with self.connection.transaction():
            with self.connection.cursor() as cur:
                cur.execute('INSERT INTO industrial.deliveries(received_at,source,source_point,payload,status,reason) VALUES (%s,%s,%s,%s,%s,%s) RETURNING delivery_id', (received_at,source,source_point,raw,status,reason))
                delivery_id = cur.fetchone()[0]
                if record:
                    cur.execute('INSERT INTO industrial.events VALUES (%s,%s,%s) ON CONFLICT DO NOTHING RETURNING event_id', (record['scenario_id'],record['event_id'],digest))
                    if cur.fetchone() is None:
                        cur.execute('SELECT payload_hash FROM industrial.events WHERE scenario_id=%s AND event_id=%s', (record['scenario_id'],record['event_id']))
                        status = 'duplicate' if cur.fetchone()[0] == digest else 'quarantined'
                        reason = None if status == 'duplicate' else 'event identity has conflicting payload'
                        cur.execute('UPDATE industrial.deliveries SET status=%s,reason=%s WHERE delivery_id=%s', (status,reason,delivery_id))
                    else:
                        cur.execute('SELECT MAX(source_timestamp) FROM industrial.measurements WHERE scenario_id=%s AND equipment_id=%s AND metric=%s', (record['scenario_id'],record['equipment_id'],record['metric']))
                        latest = cur.fetchone()[0]
                        if latest is not None:
                            from industrial_mvp.contracts import parse_time
                            if parse_time(record['source_timestamp']) < latest:
                                record['quality_flags'].append('out_of_order')
                        keys = ('scenario_id','event_id','equipment_id','metric','value','unit','source_timestamp','received_at','source','source_point','schema_version','transform_version')
                        cur.execute('INSERT INTO industrial.measurements (scenario_id,event_id,equipment_id,metric,value,unit,source_timestamp,received_at,source,source_point,schema_version,transform_version,quality_flags,delivery_id) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s::jsonb,%s)', tuple(record[k] for k in keys) + (json.dumps(record['quality_flags']),delivery_id))
        return status

    def query(self, scenario_id, equipment_id, metric, start, end, limit=1000):
        if not isinstance(scenario_id, str) or not scenario_id or len(scenario_id)>128:
            raise ValueError('scenario required')
        a, b = validate_window(equipment_id, metric, start, end, limit)
        with self.connection.cursor() as cur:
            cur.execute('SELECT event_id,source_timestamp,value,unit,quality_flags,delivery_id,source,source_point FROM industrial.measurements WHERE scenario_id=%s AND equipment_id=%s AND metric=%s AND source_timestamp >= %s AND source_timestamp < %s ORDER BY source_timestamp,event_id LIMIT %s', (scenario_id,equipment_id,metric,a,b,limit+1))
            rows = cur.fetchall()
        truncated = len(rows) > limit
        rows = rows[:limit]
        return {'scenario_id':scenario_id, 'equipment_id':equipment_id, 'metric':metric,
                'window_start':a.isoformat(), 'window_end_exclusive':b.isoformat(),
                'records':[{'event_id':r[0],'source_timestamp':r[1].isoformat(),'value':r[2],'unit':r[3],'quality_flags':r[4],'delivery_id':r[5],'source':r[6],'source_point':r[7]} for r in rows],
                'truncated':truncated}
