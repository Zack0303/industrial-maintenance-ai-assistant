import copy
import unittest
from datetime import datetime,timedelta,timezone
from industrial_mvp.monitor import evaluate_alarm, read_alarm, SCENARIO

NOW=datetime(2026,1,1,0,0,11,tzinfo=timezone.utc)

def series(metric,values,scenario=SCENARIO):
    start=NOW-timedelta(seconds=len(values)-1)
    rows=[{'event_id':'{}-{}'.format(metric,i),'source_timestamp':(start+timedelta(seconds=i)).isoformat(),
           'value':value,'unit':'degC' if metric=='bearing_temp' else '1','quality_flags':[],
           'delivery_id':i+1,'source':'mqtt','source_point':'synthetic/P-101/'+metric} for i,value in enumerate(values)]
    return {'scenario_id':scenario,'equipment_id':'P-101','metric':metric,
            'window_start':start.isoformat(),'window_end_exclusive':(NOW+timedelta(seconds=1)).isoformat(),
            'records':rows,'truncated':False}

class LiveAlarmTests(unittest.TestCase):
    def test_six_continuous_high_running_samples_trigger(self):
        temp=series('bearing_temp',[85.1,84.9,85.2,84.8,85.1,84.9]);state=series('run_state',[1]*6)
        result=evaluate_alarm('P-101',temp,state,NOW)
        self.assertEqual(result['status'],'active')
        self.assertEqual(len(result['evidence_ids']),12)
        self.assertEqual(len(result['evidence_records']),12)
        self.assertTrue(all(row['source_point'] and row['delivery_id'] for row in result['evidence_records']))
        self.assertEqual(result['rule_version'],'synthetic-live-temp-1.0')
    def test_missing_stale_or_bad_quality_never_means_normal(self):
        temp=series('bearing_temp',[85.1,84.9,85.2,84.8,85.1,84.9]);state=series('run_state',[1]*6)
        for mode in ('missing','stale','bad_quality','truncated','wrong_device'):
            with self.subTest(mode=mode):
                t,s=copy.deepcopy(temp),copy.deepcopy(state);now=NOW
                if mode=='missing':s['records'].pop(2)
                if mode=='stale':now=NOW+timedelta(seconds=4)
                if mode=='bad_quality':t['records'][-1]['quality_flags']=['bad_source_quality']
                if mode=='truncated':t['truncated']=True
                if mode=='wrong_device':s['equipment_id']='P-102'
                self.assertEqual(evaluate_alarm('P-101',t,s,now)['status'],'insufficient')
    def test_equal_threshold_and_stopped_do_not_trigger(self):
        t=series('bearing_temp',[80]*6)
        self.assertEqual(evaluate_alarm('P-101',t,series('run_state',[1]*6),NOW)['status'],'no_alarm')
        self.assertEqual(evaluate_alarm('P-101',t,series('run_state',[0]*6),NOW)['status'],'not_running')
    def test_quality_and_alarm_can_coexist_when_samples_are_separate(self):
        t=series('bearing_temp',[60,60.1,140,60.1,60,60.2,85.1,84.9,85.2,84.8,85.1,84.9])
        s=series('run_state',[1]*12)
        result=evaluate_alarm('P-101',t,s,NOW)
        self.assertEqual(result['status'],'active')
        self.assertEqual([f['type'] for f in result['quality_findings']],['suspect_jump'])
        self.assertNotIn('bearing_temp-2',result['evidence_ids'])
    def test_database_failure_is_not_no_alarm(self):
        class Broken:
            def query(self,*args):raise RuntimeError('offline')
        self.assertEqual(read_alarm(Broken(),'P-101',NOW)['status'],'unavailable')
