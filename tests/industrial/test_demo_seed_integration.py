"""Tests the first-run and repeated-run synthetic seed path via actual MQTT."""
import os
import unittest

@unittest.skipUnless(os.getenv('INDUSTRIAL_TEST_DSN') and os.getenv('INDUSTRIAL_TEST_MQTT')=='1','requires dedicated synthetic MQTT and TimescaleDB')
class DemoSeedIntegration(unittest.TestCase):
    def test_seed_replay_and_all_three_devices(self):
        import psycopg
        from industrial_mvp.seed_demo import seed
        dsn=os.environ['INDUSTRIAL_TEST_DSN']
        first=seed(dsn);second=seed(dsn)
        self.assertEqual(first,second)
        self.assertEqual(set(first),{'normal','sustained','jump','freeze','offline','insufficient'})
        with psycopg.connect(dsn) as conn:
            rows=conn.execute("SELECT equipment_id,count(*) FROM industrial.measurements WHERE scenario_id='demo-v1-sustained' GROUP BY equipment_id ORDER BY equipment_id").fetchall()
            self.assertEqual(rows,[('P-101',48),('P-102',48),('P-103',48)])
    def test_default_demo_page_after_seed(self):
        from pathlib import Path
        from unittest.mock import patch
        from streamlit.testing.v1 import AppTest
        from industrial_mvp.seed_demo import seed
        dsn=os.environ['INDUSTRIAL_TEST_DSN']
        seed(dsn)
        root=Path(__file__).resolve().parents[2]
        with patch.dict(os.environ,{'INDUSTRIAL_DSN':dsn}):
            app=AppTest.from_file(str(root/'industrial_app.py'),default_timeout=30).run()
            self.assertEqual(app.selectbox[0].value,'demo-v1-sustained')
            next(b for b in app.button if b.label.startswith('开始调查')).click().run(timeout=30)
            self.assertFalse(app.exception)
            self.assertFalse(app.error)
            report=app.session_state['industrial_report']
            self.assertEqual(report['scenario_id'],'demo-v1-sustained')
            self.assertEqual(len(report['evidence_records']),24)
            self.assertEqual(len(report['hypotheses']),1)
            self.assertEqual(report['review']['status'],'pending')
    def test_six_scenarios_in_default_ui(self):
        from pathlib import Path
        from unittest.mock import patch
        from streamlit.testing.v1 import AppTest
        from industrial_mvp.seed_demo import seed
        dsn=os.environ['INDUSTRIAL_TEST_DSN']
        seed(dsn)
        expected={'normal':(None,0,0),'sustained':(None,1,0),'jump':('suspect_jump',0,0),'freeze':('suspect_frozen',0,0),'offline':(None,0,6),'insufficient':(None,0,10)}
        root=Path(__file__).resolve().parents[2]
        with patch.dict(os.environ,{'INDUSTRIAL_DSN':dsn}):
            app=AppTest.from_file(str(root/'industrial_app.py'),default_timeout=30).run()
            for scenario,(finding,hypotheses,missing) in expected.items():
                with self.subTest(scenario=scenario):
                    app.selectbox[0].select('demo-v1-'+scenario)
                    next(b for b in app.button if b.label.startswith('开始调查')).click().run(timeout=30)
                    self.assertFalse(app.exception)
                    self.assertFalse(app.error)
                    report=app.session_state['industrial_report']
                    self.assertEqual(report['scenario_id'],'demo-v1-'+scenario)
                    self.assertEqual(len(report['hypotheses']),hypotheses)
                    self.assertEqual({f['type'] for f in report['quality_findings']},{finding} if finding else set())
                    self.assertEqual(next(q['missing_seconds'] for q in report['data_quality'] if q['metric']=='bearing_temp'),missing)
                    self.assertEqual(report['review']['status'],'pending')
