"""Local background monitor for synthetic live-alarm-v1 only."""
import os
import sys
import time
from industrial_mvp.alarm_service import AlarmService
from industrial_mvp.monitor import read_alarm
from industrial_mvp.store import PostgresStore

DSN=os.environ.get('INDUSTRIAL_DSN','postgresql://industrial@127.0.0.1:5432/industrial')
def main():
    print('Synthetic alarm worker started; no real equipment.',flush=True)
    while True:
        store=service=None
        try:
            store=PostgresStore(DSN); service=AlarmService(DSN)
            for device in ('P-101','P-102','P-103'):
                service.record(read_alarm(store,device))
        except Exception as exc:
            print('Synthetic alarm worker: database unavailable: {}'.format(type(exc).__name__),file=sys.stderr,flush=True)
        finally:
            if service: service.close()
            if store: store.close()
        time.sleep(2)
if __name__=='__main__': main()
