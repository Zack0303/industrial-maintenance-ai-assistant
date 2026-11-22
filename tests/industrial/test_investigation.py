import copy
import unittest
from industrial_mvp.investigation import build_report
from simulator.industrial_m1 import generate

START='2026-01-01T00:00:00Z'; END='2026-01-01T00:00:12Z'
class FixtureStore:
    def __init__(self,scenario): self.scenario=scenario
    def query(self,scenario,equipment,metric,start,end,limit):
        rows=[r for r in generate(42)['normalized'] if r['scenario_id']==scenario and r['equipment_id']==equipment and r['metric']==metric]
        return {'scenario_id':scenario,'equipment_id':equipment,'metric':metric,'window_start':start,'window_end_exclusive':end,'records':rows[:limit], 'truncated':len(rows)>limit}

class InvestigationTests(unittest.TestCase):
    def report(self,scenario): return build_report(FixtureStore(scenario),scenario,'P-101',START,END)
    def test_sustained_candidate_is_traceable_and_unreviewed(self):
        r=self.report('sustained')
        self.assertEqual(len(r['hypotheses']),1)
        self.assertEqual(r['hypotheses'][0]['status'],'unverified')
        self.assertEqual(len(r['hypotheses'][0]['supporting_evidence_ids']),12)
        self.assertEqual(r['document_evidence'][0]['document_id'],'MAN-SYN-P100-1.0')
        self.assertEqual(r['review']['status'],'pending')
    def test_normal_and_missing_are_not_confirmed_healthy_or_failed(self):
        for name in ('normal','jump','freeze','offline','insufficient'):
            with self.subTest(name=name):
                r=self.report(name)
                self.assertEqual(r['hypotheses'],[])
                if name in ('offline','insufficient'): self.assertTrue(any('missing' in g for g in r['gaps']))
    def test_quality_and_errors_gate_candidate(self):
        class BadStore(FixtureStore):
            def query(self,*args):
                result=super().query(*args)
                if args[2]=='bearing_temp': result['records'][6]['quality_flags'].append('bad_source_quality')
                return result
        self.assertEqual(build_report(BadStore('sustained'),'sustained','P-101',START,END)['hypotheses'],[])
        class ErrorStore(FixtureStore):
            def query(self,*args): raise RuntimeError('unavailable')
        r=build_report(ErrorStore('sustained'),'sustained','P-101',START,END)
        self.assertEqual(r['hypotheses'],[])
        self.assertTrue(any(t['status']=='error' for t in r['tool_trace']))
    def test_foreign_device_and_truncation_are_explicit(self):
        class WrongStore(FixtureStore):
            def query(self,*args):
                result=super().query(*args);result['equipment_id']='P-102';return result
        r=build_report(WrongStore('sustained'),'sustained','P-101',START,END)
        self.assertEqual(r['hypotheses'],[])
        self.assertTrue(any('inconsistent' in x for x in r['gaps']))
        self.assertTrue(any('truncated' in x for x in build_report(FixtureStore('sustained'),'sustained','P-101',START,END,5)['gaps']))
