"""Local synthetic review service; identity is simulated, never a production approval."""
import hashlib
import json
import uuid

class ReviewConflict(ValueError):
    pass

class ReviewService:
    def __init__(self, dsn):
        import psycopg
        self.connection=psycopg.connect(dsn)
    def close(self): self.connection.close()

    def save_report(self, report):
        if not isinstance(report,dict) or report.get('synthetic') is not True or report.get('review',{}).get('status')!='pending':
            raise ValueError('pending synthetic report required')
        report_id=str(uuid.UUID(report['investigation_id']))
        text=json.dumps(report,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False)
        if len(text.encode()) > 2_000_000: raise ValueError('report too large')
        digest=hashlib.sha256(text.encode()).hexdigest()
        with self.connection.transaction():
            with self.connection.cursor() as cur:
                cur.execute('INSERT INTO industrial.investigations (investigation_id,report,report_hash) VALUES (%s,%s::jsonb,%s) ON CONFLICT DO NOTHING RETURNING investigation_id',(report_id,text,digest))
                if cur.fetchone() is None:
                    cur.execute('SELECT report_hash FROM industrial.investigations WHERE investigation_id=%s',(report_id,))
                    if cur.fetchone()[0]!=digest: raise ReviewConflict('report ID reused with different content')
        return report_id

    def decide(self, report_id, request_key, decision, reviewer, note=''):
        report_id=str(uuid.UUID(report_id))
        for value,maximum in ((request_key,128),(reviewer,128)):
            if not isinstance(value,str) or not value.strip() or len(value)>maximum: raise ValueError('request key and simulated reviewer required')
        if decision not in ('accepted','modified','returned'): raise ValueError('invalid decision')
        if not isinstance(note,str) or len(note)>2000 or (decision=='modified' and not note.strip()): raise ValueError('modified decision requires a note')
        with self.connection.transaction():
            with self.connection.cursor() as cur:
                cur.execute('SELECT report,review_status FROM industrial.investigations WHERE investigation_id=%s FOR UPDATE',(report_id,))
                row=cur.fetchone()
                if not row: raise ValueError('report not found')
                report,status=row
                cur.execute('SELECT investigation_id,decision,reviewer,note FROM industrial.reviews WHERE request_key=%s',(request_key,))
                previous=cur.fetchone()
                if previous:
                    if (str(previous[0]),previous[1],previous[2],previous[3]) != (report_id,decision,reviewer,note):
                        raise ReviewConflict('request key used for another decision')
                    cur.execute('SELECT task_id FROM industrial.mock_tasks WHERE request_key=%s',(request_key,))
                    task=cur.fetchone()
                    return {'decision':decision,'task_id':str(task[0]) if task else None,'idempotent_replay':True,'identity':'simulated'}
                if status != 'pending': raise ReviewConflict('investigation already reviewed')
                cur.execute('INSERT INTO industrial.reviews (request_key,investigation_id,decision,reviewer,note) VALUES (%s,%s,%s,%s,%s)',(request_key,report_id,decision,reviewer,note))
                cur.execute('UPDATE industrial.investigations SET review_status=%s WHERE investigation_id=%s',(decision,report_id))
                task_id=None
                if decision in ('accepted','modified'):
                    task_id=str(uuid.uuid4())
                    description=note.strip() if decision=='modified' else 'Synthetic investigation follow-up: '+report['equipment_id']
                    cur.execute('INSERT INTO industrial.mock_tasks(task_id,investigation_id,request_key,status,description) VALUES (%s,%s,%s,%s,%s)',(task_id,report_id,request_key,'open',description))
                return {'decision':decision,'task_id':task_id,'idempotent_replay':False,'identity':'simulated'}

    def complete_task(self, task_id, result):
        task_id=str(uuid.UUID(task_id))
        if not isinstance(result,str) or not result.strip() or len(result)>2000: raise ValueError('synthetic result required')
        with self.connection.transaction():
            with self.connection.cursor() as cur:
                cur.execute("UPDATE industrial.mock_tasks SET status='completed',result=%s,completed_at=now() WHERE task_id=%s AND status='open' RETURNING task_id", (result,task_id))
                if cur.fetchone() is None: raise ReviewConflict('task missing or already completed')
        return {'task_id':task_id,'status':'completed','synthetic':True}
