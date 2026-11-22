"""Bounded synthetic history based on the legacy read-only work-order fixtures."""
from datetime import timedelta
from industrial_mvp.contracts import DEVICES, parse_time
from mock_mcp.server import RECORDS

# Synthetic timestamps assigned for this demonstration, not real maintenance dates.
TIMESTAMPS = {'WO-DEMO-001': '2025-12-20T10:00:00Z',
              'WO-DEMO-002': '2025-12-20T10:00:00Z'}


def search_history(equipment_id, before, days=30, limit=5):
    if equipment_id not in DEVICES:
        raise ValueError('unknown synthetic equipment')
    if isinstance(days, bool) or not isinstance(days, int) or not 1 <= days <= 90:
        raise ValueError('days must be 1..90')
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 5:
        raise ValueError('limit must be 1..5')
    end = parse_time(before)
    start = end - timedelta(days=days)
    device_records = [r for r in RECORDS if r['equipment_id'] == equipment_id]
    items = []
    for record in device_records:
        timestamp = TIMESTAMPS.get(record['id'])
        if not timestamp:
            raise ValueError('synthetic fixture lacks a timestamp mapping')
        when = parse_time(timestamp)
        if start <= when < end:
            items.append({**record, 'observed_at': timestamp, 'timestamp_basis': 'synthetic_fixture'})
    items.sort(key=lambda r: (r['observed_at'], r['id']), reverse=True)
    status = 'ok' if items else ('no_relevant_records' if device_records else 'no_records')
    return {'synthetic': True, 'equipment_id': equipment_id, 'status': status,
            'window_start': start.isoformat(), 'window_end_exclusive': end.isoformat(),
            'records': items[:limit], 'truncated': len(items) > limit}
