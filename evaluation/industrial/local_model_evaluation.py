"""End-to-end synthetic MQTT -> report -> local model selection -> mock review.

Requires the explicitly configured local Ollama model and dedicated synthetic
services. Results describe selection on self-authored cases, not accuracy or
clinical/industrial validation. No remote model calls or device control.
"""
import argparse
import copy
import json
import os
import time
from pathlib import Path
from run import evaluate
from with_review import review_cases
from industrial_mvp.narrative import ExplanationError, observation_catalog, select_observations_local


def assess_case(case, model, call=select_observations_local):
    report=case['report']; original=copy.deepcopy(report)
    output={'case':case['name'],'scenario_id':report['scenario_id'],'status':None,
            'model':model,'total_observations':len(report.get('observations',[])),
            'selected_observations':None,'omitted_observations':None,'records':None,
            'mandatory_fields_preserved':None,'report_unchanged':None,'error':None,
            'selected_view':None}
    started=time.monotonic()
    try:
        selected=call(report,model,timeout=60)
        _,catalog=observation_catalog(original)
        by_id={item['observation_id']:item for item in catalog}
        selected_items=selected['selected_observations']
        copied=all(item['observation_id'] in by_id and item==by_id[item['observation_id']]
                   for item in selected_items)
        preserved=(selected['all_unverified_hypotheses']==original['hypotheses'] and
                   selected['all_data_quality_findings']==original['quality_findings'] and
                   selected['all_evidence_gaps']==original['gaps'])
        output.update({'status':'selected','selected_observations':len(selected_items),
                       'omitted_observations':selected['unselected_observation_count'],
                       'records':len(original['evidence_records']),'source_text_and_refs_copied':copied,
                       'mandatory_fields_preserved':preserved,'selected_view':selected})
    except ExplanationError as exc:
        output.update({'status':'unavailable','error':str(exc)})
    output['report_unchanged']=report==original
    output['seconds']=round(time.monotonic()-started,3)
    return output


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',required=True,type=Path)
    parser.add_argument('--model',required=True,help='already-installed local Ollama model')
    args=parser.parse_args()
    dsn=os.environ.get('INDUSTRIAL_DSN')
    if not dsn:parser.error('INDUSTRIAL_DSN must point to a dedicated synthetic database')
    result=evaluate(dsn)
    model_cases=[assess_case(case,args.model) for case in result['cases']]
    reviewed=review_cases(result,dsn)
    output={'synthetic':True,'description':'self-authored regression; not industrial accuracy or actual human review',
            'model':args.model,'model_role':'select existing observation IDs only; no authored explanations',
            'scenario_evaluation':reviewed,'model_cases':model_cases,
            'limitations':['Model selection completeness is not semantic or safety validation.',
                           'Records, rules, expectations and review decisions are synthetic and self-authored.',
                           'No real devices or paid API; model does not create tasks or confirm diagnoses.']}
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(output,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    for scenario,model_case in zip(reviewed['cases'],model_cases):
        print('{}: workflow={} model={} omitted={}'.format(scenario['name'],scenario['passed'],model_case['status'],model_case['omitted_observations']))
    ok=all(c['passed'] for c in reviewed['cases']) and all(
        c['report_unchanged'] and c['status']=='selected' and c['source_text_and_refs_copied'] and c['mandatory_fields_preserved']
        for c in model_cases)
    return 0 if ok else 1
if __name__=='__main__':raise SystemExit(main())
