"""Validation and normalization shared by protocol adapters."""
import json
import math
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = json.loads((ROOT / 'fixtures/industrial/registry.json').read_text(encoding='utf-8'))
DEVICES = {d['equipment_id']: d for d in REGISTRY['devices']}
POINTS = REGISTRY['points']

class InvalidRecord(ValueError):
    pass

def parse_time(value):
    if not isinstance(value, str):
        raise InvalidRecord('timestamp must be an ISO-8601 string')
    try:
        parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
    except ValueError as exc:
        raise InvalidRecord('invalid timestamp') from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise InvalidRecord('timestamp must include timezone')
    return parsed.astimezone(timezone.utc)

def normalize(payload, source, source_point, received_at):
    """Normalize a synthetic wire object. Producer-supplied quality is never trusted."""
    if not isinstance(payload, dict) or payload.get('synthetic') is not True:
        raise InvalidRecord('synthetic object required')
    if payload.get('schema_version') != '1.0.0':
        raise InvalidRecord('unsupported schema version')
    for name in ('event_id', 'scenario_id', 'equipment_id', 'metric'):
        if not isinstance(payload.get(name), str) or not payload[name] or len(payload[name]) > 128:
            raise InvalidRecord('invalid ' + name)
    device = DEVICES.get(payload['equipment_id'])
    if device is None or payload['metric'] not in device['points']:
        raise InvalidRecord('unknown device or metric')
    point = POINTS[payload['metric']]
    if payload.get('unit') != point['unit']:
        raise InvalidRecord('unsupported unit')
    value = payload.get('value')
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise InvalidRecord('invalid value')
    if 'allowed' in point and value not in point['allowed']:
        raise InvalidRecord('invalid state')
    timestamp = parse_time(payload.get('source_timestamp'))
    received = parse_time(received_at)
    flags = []
    if (received - timestamp).total_seconds() > 30:
        flags.append('stale')
    if (timestamp - received).total_seconds() > 5:
        flags.append('future_timestamp')
    return {**{k: payload[k] for k in ('schema_version','synthetic','scenario_id','event_id','equipment_id','metric','value','unit')},
            'source_timestamp': timestamp.isoformat(), 'received_at': received.isoformat(),
            'source': source, 'source_point': source_point, 'quality_flags': flags,
            'transform_version': 'identity-1.0'}

def wire_record(record):
    """Map M1 normalized fixture to the synthetic protocol payload, excluding labels."""
    keys = ('schema_version','synthetic','scenario_id','event_id','equipment_id','metric','value','unit','source_timestamp')
    return {k: record[k] for k in keys}

def validate_window(equipment_id, metric, start, end, limit):
    if equipment_id not in DEVICES or metric not in DEVICES[equipment_id]['points']:
        raise ValueError('unknown device or metric')
    a, b = parse_time(start), parse_time(end)
    if a.microsecond or b.microsecond:
        raise ValueError('window boundaries must be aligned to whole seconds')
    if a >= b or (b-a).total_seconds() > 86400:
        raise ValueError('window must be positive and at most 24 hours')
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 10000:
        raise ValueError('limit must be 1..10000')
    return a, b
