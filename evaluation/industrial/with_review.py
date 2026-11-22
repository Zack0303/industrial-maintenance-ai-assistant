"""Synthetic MQTT-to-report scenarios followed by simulated human-review actions.

Writes uniquely named synthetic investigations and mock tasks to the configured
local test database. This is a developer-authored workflow regression, not an
actual human review, an authorization system, or a maintenance decision.
"""
import argparse
import json
import os
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from industrial_mvp.review import ReviewService
from run import evaluate

DECISIONS={'normal':'returned','sustained':'accepted','jump':'returned','freeze':'returned',
           'offline':'returned','insufficient':'returned','combined':'modified'}
REVIEWER='synthetic-evaluation-engineer'
RESULT='Synthetic example: simulated task completed; no real maintenance occurred.'


def review_cases(result,dsn):
    import psycopg
    service=ReviewService(dsn)
    try:
        for case in result['cases']:
            name=case['name'];decision=DECISIONS[name]
            note=('Synthetic modified follow-up for demonstration.' if decision=='modified' else
                  'Synthetic review for evaluation; not an actual human decision.')
            request_key=result['run_id']+'-review-'+name
            investigation_id=service.save_report(case['report'])
            first=service.decide(investigation_id,request_key,decision,REVIEWER,note)
            replay=service.decide(investigation_id,request_key,decision,REVIEWER,note)
            completion=None
            if first['task_id'] is not None:
                completion=service.complete_task(first['task_id'],RESULT)
            with psycopg.connect(dsn) as conn:
                row=conn.execute('''SELECT r.decision,r.reviewer,r.note,r.reviewed_at,i.review_status,
                                           t.task_id,t.status,t.result,t.completed_at
                                      FROM industrial.investigations i
                                      JOIN industrial.reviews r ON r.investigation_id=i.investigation_id
                                      LEFT JOIN industrial.mock_tasks t ON t.investigation_id=i.investigation_id
                                     WHERE i.investigation_id=%s''',(investigation_id,)).fetchone()
                task_count=conn.execute('SELECT count(*) FROM industrial.mock_tasks WHERE investigation_id=%s',(investigation_id,)).fetchone()[0]
            wants_task=decision in ('accepted','modified')
            actual={'decision':row[0],'reviewer':row[1],'note':row[2],'reviewed_at':row[3].isoformat(),
                    'persisted_review_status':row[4], 'task_id':str(row[5]) if row[5] else None,
                    'task_status':row[6],'task_result':row[7],
                    'task_completed_at':row[8].isoformat() if row[8] else None,'task_count':task_count,
                    'replay_idempotent':replay['idempotent_replay'],
                    'replay_task_matches':replay['task_id']==first['task_id'],
                    'completion_status':completion['status'] if completion else None}
            expected={'decision':decision,'task_count':1 if wants_task else 0,
                      'task_status':'completed' if wants_task else None,
                      'replay_idempotent':True,'replay_task_matches':True}
            passed=(case['passed'] and all(actual[key]==value for key,value in expected.items())
                    and actual['persisted_review_status']==decision and actual['reviewer']==REVIEWER
                    and actual['note']==note and bool(actual['task_id'])==wants_task
                    and (actual['task_result']==RESULT if wants_task else actual['task_result'] is None))
            case['simulated_review']={'synthetic':True,'expected':expected,'actual':actual,'passed':passed,
                                      'note':'Automated simulation, not a real engineer decision.'}
            case['passed']=passed
        result['review_scope']='Automated synthetic review and local task records; not actual human approval.'
        return result
    finally:
        service.close()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    dsn=os.environ.get('INDUSTRIAL_DSN','postgresql://industrial@127.0.0.1:5432/industrial')
    result=review_cases(evaluate(dsn),dsn)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    for case in result['cases']:
        print('{}: {}'.format(case['name'],'PASS' if case['passed'] else 'FAIL'))
    print('Saved:',args.output)
    return 0 if all(c['passed'] for c in result['cases']) else 1

if __name__=='__main__': raise SystemExit(main())
