"""Offline audit of saved, synthetic MQTT regression reports; not diagnostic validation."""
import argparse
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from industrial_mvp.contracts import DEVICES


def timestamp(value):
    result = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if result.tzinfo is None:
        raise ValueError('timezone required')
    return result


def check_case(case, manuals):
    """Compare retained evidence to synthetic inputs and one narrow rule's meaning."""
    errors = []
    report = case['report']
    equipment = report['equipment_id']
    start, end = timestamp(report['window_start']), timestamp(report['window_end_exclusive'])
    inputs = case['synthetic_inputs']
    source = {row['event_id']: row for row in inputs}
    if len(source) != len(inputs):
        errors.append('duplicate input event IDs')
    if not report.get('synthetic') or not inputs or any(
        not r.get('synthetic') or r['equipment_id'] != equipment or r['scenario_id'] != report['scenario_id']
        for r in inputs
    ):
        errors.append('input device, scenario or synthetic context mismatch')
    records = report['evidence_records']
    evidence = {r['event_id']: r for r in records}
    if len(evidence) != len(records):
        errors.append('duplicate report evidence IDs')
    expected_ids = {r['event_id'] for r in inputs if r['metric'] in ('bearing_temp', 'run_state') and start <= timestamp(r['source_timestamp']) < end}
    if set(evidence) != expected_ids:
        errors.append('report records differ from eligible input records')
    for event_id, record in evidence.items():
        original = source.get(event_id)
        if not original:
            errors.append('record not in input: ' + event_id)
            continue
        if any(record[k] != original[k] for k in ('metric', 'value', 'unit')) or timestamp(record['source_timestamp']) != timestamp(original['source_timestamp']):
            errors.append('record value, unit, metric or time mismatch: ' + event_id)
        if not start <= timestamp(record['source_timestamp']) < end:
            errors.append('record outside window: ' + event_id)
        if not record.get('delivery_id') or record.get('source') != 'mqtt':
            errors.append('missing MQTT delivery reference: ' + event_id)
    for group, fields in (('observations', ('evidence_ids',)), ('quality_findings', ('evidence_ids', 'affected_event_ids')), ('hypotheses', ('supporting_evidence_ids', 'contradicting_evidence_ids'))):
        for item in report[group]:
            for field in fields:
                if not set(item.get(field, [])).issubset(evidence):
                    errors.append(group + ' contains unknown ' + field)
    device = DEVICES[equipment]
    for doc in report['document_evidence']:
        matching = [m for m in manuals if m['document_id'] == device['manual_id'] and m['model'] == device['model'] and m['version'] == doc['version']]
        if len(matching) != 1 or doc['document_id'] != device['manual_id'] or doc['model'] != device['model'] or not any(s['section_id'] == doc['section_id'] and s['text'] == doc['text'] for s in matching[0]['sections']):
            errors.append('manual model or quoted section mismatch')
    if len(report['document_evidence']) != 1:
        errors.append('expected one applicable synthetic manual section')
    temperatures = [r for r in records if r['metric'] == 'bearing_temp']
    ranges = [o for o in report['observations'] if o.get('metric') == 'bearing_temp']
    if temperatures:
        expected_text = '{} bearing temperature samples; range {} to {} degC'.format(len(temperatures), min(r['value'] for r in temperatures), max(r['value'] for r in temperatures))
        if len(ranges) != 1 or ranges[0]['text'] != expected_text or set(ranges[0]['evidence_ids']) != {r['event_id'] for r in temperatures}:
            errors.append('temperature observation does not match its records')
    elif ranges:
        errors.append('temperature observation without samples')
    affected = {i for finding in report['quality_findings'] for i in finding['affected_event_ids']}
    blocking = {'bad_source_quality', 'future_timestamp', 'suspect_jump', 'suspect_frozen'}
    for hypothesis in report['hypotheses']:
        rows = [evidence.get(i) for i in hypothesis['supporting_evidence_ids']]
        temps = sorted((r for r in rows if r and r['metric'] == 'bearing_temp'), key=lambda r: timestamp(r['source_timestamp']))
        states = [r for r in rows if r and r['metric'] == 'run_state']
        if (hypothesis['status'] != 'unverified' or len(rows) != 12 or len(temps) != 6 or len(states) != 6
            or any(r['value'] <= 80 for r in temps) or any(r['value'] != 1 for r in states)
            or any(r['event_id'] in affected or set(r['quality_flags']) & blocking for r in rows if r)
            or {timestamp(r['source_timestamp']) for r in temps} != {timestamp(r['source_timestamp']) for r in states}
            or any(timestamp(temps[i]['source_timestamp']) != timestamp(temps[0]['source_timestamp']) + timedelta(seconds=i) for i in range(len(temps)))):
            errors.append('hypothesis unsupported by six matching consecutive running high-temperature samples')
    return errors


def audit(result, manuals):
    return [{'name': case['name'], 'errors': check_case(case, manuals)} for case in result['cases']]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('result', type=Path)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    data = json.loads(args.result.read_text())
    manuals = json.loads((ROOT / 'fixtures/industrial/manuals.json').read_text())['documents']
    checks = audit(data, manuals)
    out = {'synthetic': True, 'input_result': str(args.result), 'checks': checks,
           'scope': 'input/report consistency and narrow six-sample support; no real-world diagnostic accuracy or DB delivery re-query'}
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(out, ensure_ascii=False, indent=2) + '\n')
    for item in checks:
        print(item['name'] + ': ' + ('PASS' if not item['errors'] else 'FAIL ' + '; '.join(item['errors'])))
    return 1 if not checks or any(c['errors'] for c in checks) else 0

if __name__ == '__main__':
    raise SystemExit(main())
