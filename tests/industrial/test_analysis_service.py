import unittest
from industrial_mvp.analysis import analyze_window
from simulator.industrial_m1 import generate

START='2026-01-01T00:00:00Z';END='2026-01-01T00:00:12Z'
class Store:
    def query(self,scenario,equipment,metric,start,end,limit):
        rows=[dict(r,delivery_id=i+1) for i,r in enumerate(generate(42)['normalized']) if r['scenario_id']==scenario and r['equipment_id']==equipment and r['metric']==metric]
        return {'scenario_id':scenario,'equipment_id':equipment,'metric':metric,'window_start':start,'window_end_exclusive':end,'records':rows[:limit],'truncated':len(rows)>limit}

class AnalysisServiceTests(unittest.TestCase):
    def test_candidates_are_scoped_and_evidence_backed(self):
        r=analyze_window(Store(),'sustained','P-101',START,END)
        self.assertEqual(r['status'],'ok')
        self.assertEqual(r['rule_version'],'example-1.0')
        self.assertEqual(r['hypotheses'][0]['status'],'unverified')
        evidence={row['event_id'] for row in r['evidence_records']}
        self.assertTrue(set(r['hypotheses'][0]['supporting_evidence_ids']).issubset(evidence))
        self.assertEqual(len(r['hypotheses'][0]['supporting_evidence_ids']),12)
        self.assertTrue(all(row['source_point'] and row['delivery_id'] for row in r['evidence_records']))
    def test_empty_is_distinct_from_failure(self):
        self.assertEqual(analyze_window(Store(),'empty','P-101',START,END)['status'],'no_records')
        class Failed(Store):
            def query(self,*args):raise RuntimeError('unavailable')
        with self.assertRaises(RuntimeError):analyze_window(Failed(),'normal','P-101',START,END)
    def test_limits_and_source_validation(self):
        with self.assertRaises(ValueError):analyze_window(Store(),'normal','P-999',START,END)
        with self.assertRaises(ValueError):analyze_window(Store(),'normal','P-101',START,END,0)
        class NoProvenance(Store):
            def query(self,*args):
                result=super().query(*args)
                for row in result['records']:row['delivery_id']=None
                return result
        with self.assertRaises(ValueError):analyze_window(NoProvenance(),'normal','P-101',START,END)
    def test_quality_candidates_are_separate_from_device_hypotheses(self):
        jump=analyze_window(Store(),'jump','P-101',START,END)
        self.assertEqual([x['type'] for x in jump['quality_findings']],['suspect_jump'])
        self.assertEqual(jump['hypotheses'],[])

    def test_quality_and_device_candidates_can_coexist(self):
        class Combined(Store):
            def query(self,*args):
                result=super().query(*args)
                if args[2]=='bearing_temp':
                    next(row for row in result['records'] if row['event_id'].endswith(':02'))['value']=140.0
                return result
        report=analyze_window(Combined(),'sustained','P-101',START,END)
        self.assertEqual([finding['type'] for finding in report['quality_findings']],['suspect_jump'])
        self.assertEqual(len(report['hypotheses']),1)
        affected={x for f in report['quality_findings'] for x in f['affected_event_ids']}
        self.assertTrue(affected)
        self.assertTrue(affected.isdisjoint(report['hypotheses'][0]['supporting_evidence_ids']))
        self.assertEqual(report['hypotheses'][0]['status'],'unverified')
