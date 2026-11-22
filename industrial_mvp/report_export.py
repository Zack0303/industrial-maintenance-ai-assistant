"""Build a downloadable synthetic investigation snapshot; no database writes."""
import json
from datetime import datetime, timezone


def export_snapshot(report, session_review=None, session_task_result=None, session_explanation=None):
    """Keep the initial report and session decisions separate and explicitly labeled."""
    if not isinstance(report,dict) or report.get('synthetic') is not True:
        raise ValueError('synthetic report required')
    if report.get('review',{}).get('status')!='pending':
        raise ValueError('initial pending report required')
    if session_review is not None:
        if not isinstance(session_review,dict) or session_review.get('identity')!='simulated':
            raise ValueError('simulated session review required')
        if session_review.get('decision') not in ('accepted','modified','returned'):
            raise ValueError('invalid simulated session decision')
        if session_review['decision']=='returned' and session_review.get('task_id'):
            raise ValueError('returned reviews cannot create tasks')
        if session_review['decision'] in ('accepted','modified') and not session_review.get('task_id'):
            raise ValueError('accepted or modified review requires a simulated task')
    if session_task_result is not None:
        if not isinstance(session_task_result,str) or not session_task_result.strip():
            raise ValueError('non-empty synthetic task result required')
        if not session_review or not session_review.get('task_id'):
            raise ValueError('session task result requires a simulated task')
    if session_explanation is not None:
        if not isinstance(session_explanation,dict) or session_explanation.get('verified_semantics') is not False:
            raise ValueError('unverified explanation marker required')
    payload={'format_version':'synthetic-investigation-snapshot-1.0', 'synthetic':True,
             'exported_at_utc':datetime.now(timezone.utc).isoformat(),
             'scope':'Browser-session snapshot; not an authoritative audit log or live database read.',
             'report_snapshot_at_generation':report,
             'review_recorded_in_this_session':session_review,
             'task_result_recorded_in_this_session':session_task_result,
             'optional_unverified_explanation_from_session':session_explanation}
    text=json.dumps(payload,ensure_ascii=False,indent=2,allow_nan=False)+'\n'
    if len(text.encode('utf-8'))>2_100_000:
        raise ValueError('snapshot exceeds size limit')
    return text
