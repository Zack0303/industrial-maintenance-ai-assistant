import unittest
from industrial_mvp.quality_rules import detect
from simulator.industrial_m1 import generate

def rows(scenario,metric):
    # Ignore injected M1 flags: a real adapter does not receive scenario labels.
    return [dict(r,quality_flags=[]) for r in generate(42)['normalized'] if r['scenario_id']==scenario and r['equipment_id']=='P-101' and r['metric']==metric]

class QualityRuleTests(unittest.TestCase):
    def test_six_fixtures_without_prelabelled_flags(self):
        for scenario,expected in [('normal',set()),('sustained',set()),('jump',{'suspect_jump'}),('freeze',{'suspect_frozen'}),('offline',set()),('insufficient',set())]:
            with self.subTest(scenario=scenario):
                a=rows(scenario,'bearing_temp');b=rows(scenario,'run_state')
                findings=detect(a,b)
                self.assertEqual({f['type'] for f in findings},expected)
                all_ids={r['event_id'] for r in a+b}
                for finding in findings:
                    self.assertTrue(set(finding['evidence_ids']).issubset(all_ids))
                    self.assertTrue(set(finding['affected_event_ids']).issubset(all_ids))
    def test_constant_while_stopped_or_with_missing_state_is_not_freeze(self):
        a=rows('freeze','bearing_temp'); b=rows('freeze','run_state')
        for row in b: row['value']=0
        self.assertEqual(detect(a,b),[])
        self.assertEqual(detect(a,[]),[])
    def test_bad_source_cannot_support_freeze_or_spike(self):
        a=rows('freeze','bearing_temp');b=rows('freeze','run_state')
        a[8]['quality_flags']=['bad_source_quality']
        self.assertEqual(detect(a,b),[])
        a=rows('jump','bearing_temp');b=rows('jump','run_state')
        a[6]['quality_flags']=['bad_source_quality']
        self.assertEqual(detect(a,b),[])
    def test_trend_step_is_not_an_isolated_jump(self):
        a=rows('sustained','bearing_temp');b=rows('sustained','run_state')
        for row in a[6:]:row['value']=100
        self.assertEqual(detect(a,b),[])

class ReportQualityTests(unittest.TestCase):
    def test_report_derives_quality_without_injected_labels(self):
        from industrial_mvp.investigation import build_report
        class Store:
            def query(self,scenario,equipment,metric,start,end,limit):
                data=rows(scenario,metric)
                return {'scenario_id':scenario,'equipment_id':equipment,'metric':metric,'window_start':start,'window_end_exclusive':end,'records':data,'truncated':False}
        for scenario,kind in [('jump','suspect_jump'),('freeze','suspect_frozen')]:
            with self.subTest(scenario=scenario):
                report=build_report(Store(),scenario,'P-101','2026-01-01T00:00:00Z','2026-01-01T00:00:12Z')
                self.assertIn(kind,[f['type'] for f in report['quality_findings']])
                self.assertEqual(report['hypotheses'],[])
                self.assertTrue(any('Data-quality candidates' in g for g in report['gaps']))
                refs={r['event_id'] for r in report['evidence_records']}
                self.assertTrue(all(set(f['evidence_ids']).issubset(refs) for f in report['quality_findings']))
    def test_device_candidate_and_quality_issue_can_coexist(self):
        from industrial_mvp.investigation import build_report
        class Store:
            def query(self,scenario,equipment,metric,start,end,limit):
                data=rows('normal',metric)
                if metric=='bearing_temp':
                    for r in data[:6]: r['value']=85.0
                    data[6]['value']=60.0;data[7]['value']=140.0;data[8]['value']=60.0
                return {'scenario_id':scenario,'equipment_id':equipment,'metric':metric,'window_start':start,'window_end_exclusive':end,'records':data,'truncated':False}
        report=build_report(Store(),'combined','P-101','2026-01-01T00:00:00Z','2026-01-01T00:00:12Z')
        self.assertEqual(len(report['hypotheses']),1)
        self.assertEqual([f['type'] for f in report['quality_findings']],['suspect_jump'])
