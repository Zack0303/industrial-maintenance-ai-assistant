"""Query synthetic data from local TimescaleDB; prints JSON and quality summary."""
import argparse
import json
import os
from industrial_mvp.store import PostgresStore
from industrial_mvp.quality import summarize

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--scenario', required=True)
    p.add_argument('--equipment', required=True)
    p.add_argument('--metric', required=True)
    p.add_argument('--start', required=True)
    p.add_argument('--end', required=True)
    p.add_argument('--limit', type=int, default=1000)
    args = p.parse_args()
    store = PostgresStore(os.environ.get('INDUSTRIAL_DSN','postgresql://industrial@127.0.0.1:5432/industrial'))
    try:
        result = store.query(args.scenario,args.equipment,args.metric,args.start,args.end,args.limit)
        print(json.dumps({'result':result,'quality':summarize(result)}, ensure_ascii=False, indent=2))
    finally:
        store.close()
if __name__ == '__main__': main()
