"""Deterministic synthetic contract fixtures; no network or machinery access."""
import argparse
import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = json.loads((ROOT / 'fixtures/industrial/registry.json').read_text(encoding='utf-8'))
SCENARIOS = ('normal', 'sustained', 'jump', 'freeze', 'offline', 'insufficient')
START = datetime(2026, 1, 1, tzinfo=timezone.utc)


def stamp(t):
    return t.isoformat().replace('+00:00', 'Z')


def generate(seed=42):
    rng = random.Random(seed)
    raw, normalized, cases = [], [], []
    for scenario in SCENARIOS:
        target = 'P-101'
        ids = []
        for tick in range(12):
            t = START + timedelta(seconds=tick)
            for device in REGISTRY['devices']:
                for metric in device['points']:
                    if device['equipment_id'] == target and scenario == 'offline' and tick >= 6:
                        continue
                    if device['equipment_id'] == target and scenario == 'insufficient' and tick >= 2:
                        continue
                    point = REGISTRY['points'][metric]
                    value = point['simulation_baseline']
                    if metric != 'run_state':
                        value = round(value + rng.choice([-0.2, -0.1, 0.1, 0.2]), 1)
                    flags = []
                    if device['equipment_id'] == target and metric == 'bearing_temp':
                        if scenario == 'sustained' and tick >= 6:
                            value = 85.0
                        if scenario == 'jump' and tick == 6:
                            value, flags = 140.0, ['suspect_jump']
                        if scenario == 'freeze' and tick >= 4:
                            value = 60.0
                            if tick >= 11:
                                flags = ['suspect_frozen']
                    event_id = '{}:{}:{}:{:02d}'.format(scenario, device['equipment_id'], metric, tick)
                    source_point = 'synthetic/{}/{}'.format(device['equipment_id'], metric)
                    received = stamp(t + timedelta(milliseconds=100))
                    raw.append({'schema_version':'1.0.0','synthetic':True,'scenario_id':scenario,
                                'event_id':event_id,'source':'fixture-generator','source_point':source_point,
                                'source_timestamp':stamp(t),'received_at':received,
                                'payload':{'value':value,'unit':point['unit']}})
                    normalized.append({'schema_version':'1.0.0','synthetic':True,'scenario_id':scenario,
                                       'event_id':event_id,'equipment_id':device['equipment_id'],
                                       'metric':metric,'value':value,'unit':point['unit'],
                                       'source_timestamp':stamp(t),'received_at':received,
                                       'source':'fixture-generator','source_point':source_point,
                                       'quality_flags':flags,'transform_version':'identity-1.0'})
                    if device['equipment_id'] == target and metric == 'bearing_temp':
                        ids.append(event_id)
        cases.append({'scenario_id':scenario,'equipment_id':target,'window_start':stamp(START),
                      'window_end_exclusive':stamp(START + timedelta(seconds=12)),
                      'temperature_event_ids':ids})
    return {'seed':seed,'raw':raw,'normalized':normalized,'cases':cases}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seed', type=int, default=42)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(generate(args.seed), ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Wrote synthetic fixtures to {}'.format(args.output))


if __name__ == '__main__':
    main()
