"""Database transactions and idempotency for local synthetic human review."""
import os
import unittest
import uuid
from industrial_mvp.review import ReviewConflict, ReviewService

@unittest.skipUnless(os.getenv('INDUSTRIAL_TEST_DSN'),'requires dedicated synthetic TimescaleDB with review migration')
class ReviewIntegration(unittest.TestCase):
    def setUp(self):
        self.service=ReviewService(os.environ['INDUSTRIAL_TEST_DSN'])
    def tearDown(self): self.service.close()
    def report(self):
        return {'investigation_id':str(uuid.uuid4()),'synthetic':True,'equipment_id':'P-101','review':{'status':'pending'}}
    def test_accept_is_idempotent_and_records_outcome(self):
        report=self.report(); key='request-'+uuid.uuid4().hex
        rid=self.service.save_report(report)
        self.assertEqual(self.service.save_report(report),rid)
        first=self.service.decide(rid,key,'accepted','simulated-engineer')
        again=self.service.decide(rid,key,'accepted','simulated-engineer')
        self.assertTrue(again['idempotent_replay']);self.assertEqual(first['task_id'],again['task_id'])
        with self.assertRaises(ReviewConflict): self.service.decide(rid,key,'modified','simulated-engineer','changed')
        with self.assertRaises(ReviewConflict): self.service.decide(rid,'other-'+key,'accepted','simulated-engineer')
        self.assertEqual(self.service.complete_task(first['task_id'],'Synthetic finding')['status'],'completed')
        with self.assertRaises(ReviewConflict): self.service.complete_task(first['task_id'],'again')
    def test_return_and_modified(self):
        rid=self.service.save_report(self.report())
        self.assertIsNone(self.service.decide(rid,uuid.uuid4().hex,'returned','simulated-engineer')['task_id'])
        rid=self.service.save_report(self.report())
        with self.assertRaises(ValueError): self.service.decide(rid,uuid.uuid4().hex,'modified','simulated-engineer')
        out=self.service.decide(rid,uuid.uuid4().hex,'modified','simulated-engineer','Synthetic alternative')
        self.assertIsNotNone(out['task_id'])
    def test_report_identity_and_content_conflicts(self):
        report=self.report();rid=self.service.save_report(report);report['equipment_id']='P-102'
        with self.assertRaises(ReviewConflict): self.service.save_report(report)
        with self.assertRaises(ValueError): self.service.save_report({'synthetic':False,'investigation_id':rid})
