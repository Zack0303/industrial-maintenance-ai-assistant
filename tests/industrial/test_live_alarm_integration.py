"""Real synthetic MQTT -> database -> polling alarm; no real device access."""
import os
import subprocess
import sys
import time
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]

@unittest.skipUnless(os.getenv('INDUSTRIAL_TEST_DSN') and os.getenv('INDUSTRIAL_TEST_MQTT')=='1',
                     'requires dedicated synthetic MQTT and TimescaleDB')
class LiveAlarmIntegration(unittest.TestCase):
    def test_live_alarm_triggers_clears_and_becomes_stale(self):
        from industrial_mvp.monitor import read_alarm
        from industrial_mvp.store import PostgresStore
        dsn=os.environ['INDUSTRIAL_TEST_DSN']
        process=subprocess.Popen([sys.executable,'-B','-m','simulator.live_alarm_demo','--duration','22'],
                                 cwd=str(ROOT),env={**os.environ,'INDUSTRIAL_DSN':dsn},
                                 stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
        store=PostgresStore(dsn);seen=[]
        try:
            deadline=time.monotonic()+35
            while process.poll() is None and time.monotonic()<deadline:
                status=read_alarm(store,'P-101')
                seen.append(status['status'])
                time.sleep(.35)
            if process.poll() is None:self.fail('synthetic publisher timed out')
            output=process.communicate(timeout=5)[0]
            self.assertEqual(process.returncode,0,output[-2500:])
            seen.append(read_alarm(store,'P-101')['status'])
            self.assertIn('active',seen,seen)
            self.assertIn('no_alarm',seen[seen.index('active')+1:],seen)
            time.sleep(4)
            self.assertEqual(read_alarm(store,'P-101')['status'],'insufficient')
        finally:
            if process.poll() is None:
                process.terminate()
                try:process.wait(timeout=5)
                except subprocess.TimeoutExpired:process.kill();process.wait(timeout=5)
            if process.stdout:process.stdout.close()
            store.close()
