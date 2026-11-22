import unittest
from pathlib import Path
from unittest.mock import patch
from streamlit.testing.v1 import AppTest

ROOT=Path(__file__).resolve().parents[2]
class FakeStore:
    def __init__(self,dsn):pass
    def close(self):pass

def fake_alarm(store,device):
    return {'status':'active' if device=='P-101' else 'insufficient','equipment_id':device,
            'reason':'no_temperature_or_state_data','scenario_id':'live-alarm-v1',
            'rule_version':'synthetic-live-temp-1.0','quality_findings':[],'evidence_ids':[]}

class LiveAlarmUITests(unittest.TestCase):
    def test_page_monitor_shows_alarm_and_missing_data(self):
        with patch('industrial_mvp.store.PostgresStore',FakeStore),patch('industrial_mvp.monitor.read_alarm',fake_alarm):
            app=AppTest.from_file(str(ROOT/'industrial_app.py'),default_timeout=20).run()
            self.assertFalse(app.exception)
            next(c for c in app.checkbox if c.label.startswith('开启页面内模拟监控')).check().run()
            self.assertFalse(app.exception)
            self.assertTrue(any('P-101' in e.value for e in app.error))
            self.assertTrue(any('P-102' in w.value and '不能判断' in w.value for w in app.warning))
            self.assertIn('live / 模拟实时告警',app.selectbox[0].options)
