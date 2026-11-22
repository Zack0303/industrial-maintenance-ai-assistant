"""Window-level quality summary. Missing samples are not fabricated measurements."""
from collections import Counter
from datetime import timedelta
from industrial_mvp.contracts import parse_time

def summarize(result):
    start = parse_time(result['window_start'])
    end = parse_time(result['window_end_exclusive'])
    records = result['records']
    # M1's one-second cadence applies to this synthetic source only. Counting
    # distinct seconds prevents duplicate timestamps from hiding a gap.
    seconds = {int((parse_time(r['source_timestamp']) - start).total_seconds()) for r in records}
    expected = max(0, int((end-start).total_seconds()))
    flags = Counter(flag for record in records for flag in record['quality_flags'])
    return {'sample_count':len(records), 'expected_samples':expected,
            'missing_samples':None if result['truncated'] else max(0, expected-len(seconds)),
            'quality_flag_counts':dict(flags), 'truncated':result['truncated'],
            'note':'Synthetic 1-second cadence; missing count unavailable if results truncated.'}
