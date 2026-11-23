"""Research-only free-text local model experiment, never used for decisions.

Uses only pre-saved synthetic reports and a loopback Ollama service. Outputs
must be reviewed manually; ID/shape checks and simple wording signals do not
establish factual grounding or safe industrial advice.
"""
import argparse
import copy
import json
import sys
import time
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from industrial_mvp.narrative import explain_local, ExplanationError


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--model',required=True);parser.add_argument('--output',required=True,type=Path)
    args=parser.parse_args()
    source=json.loads((ROOT/'evaluation/industrial/results/2026-11-23-end-to-end-local-model.json').read_text())
    results=[]
    for case in source['scenario_evaluation']['cases']:
        report=case['report'];before=copy.deepcopy(report);start=time.monotonic()
        row={'case':case['name'],'status':None,'output':None,'error':None,'report_unchanged':None,'wording_signals':None}
        try:
            out=explain_local(report,args.model,timeout=60)
            content=(out['explanation']+' '+' '.join(out['uncertainties'])).lower()
            # Research triage only: these keywords can miss or misclassify claims.
            signals={'current_word_present':any(k in content for k in ('当前','目前','现在','current','currently','right now')),
                     'confirmation_word_present':any(k in content for k in ('已确认','确定是','confirmed','definitely')),
                     'uncertainty_word_present':any(k in content for k in ('可能','尚未','未确认','不确定','未能','may','might','uncertain','unconfirmed'))}
            row.update({'status':'shape_and_ids_valid','output':out,'wording_signals':signals})
        except ExplanationError as exc:
            row.update({'status':'rejected_or_unavailable','error':str(exc)})
        row['report_unchanged']=report==before;row['seconds']=round(time.monotonic()-start,3);results.append(row)
        print('{}: {}'.format(case['name'],row['status']),flush=True)
    output={'synthetic':True,'model':args.model,'provider':'local_ollama',
            'scope':'Research only, free-text output is not used by UI, alerts or tasks.',
            'limitations':['Shape and ID checks do not verify semantic support.',
                           'Keyword wording signals are weak triage hints, not automated factual validation.',
                           'Cases and reports are self-authored; no industrial accuracy or real human review.'],
            'cases':results}
    args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_text(json.dumps(output,ensure_ascii=False,indent=2)+'\n')
    return 0 if all(r['report_unchanged'] for r in results) else 1
if __name__=='__main__':raise SystemExit(main())
