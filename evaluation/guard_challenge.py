"""Measure deterministic document hints on the fixed fictional challenge set.

No LLM, key, LangGraph, MCP, answerability model, or remote network is used.
This measures document selection and generation gating, not generated answers.
"""
import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from evidence_check import assess_documents
from evaluation.challenge import load_cases
from evaluation.run import ratio
from qa import retrieve


def evaluate_hints(cases, data_root, retriever=retrieve):
    rows = []
    for case in cases:
        directory = data_root / 'zh' if case['language'] == 'zh' else data_root
        passages = retriever(case['question'], directory, limit=3)
        # The app skips assess_documents when passages are empty; separately record
        # no-document gating instead of treating it as a guard-rule success.
        hint = assess_documents(case['question'], passages) if passages else None
        has_evidence = case['expected_source'] is not None
        expected_present = any(p.source == case['expected_source'] and
                               case['expected_text'] in p.text for p in passages) if has_evidence else None
        rows.append({
            'id': case['id'], 'language': case['language'], 'category': case['category'],
            'answerable_label': has_evidence, 'documents_found': bool(passages),
            'expected_top3': expected_present, 'hint': hint.code if hint else 'no_documents',
            'blocked_by_hint': bool(hint and hint.block_generation),
        })
    return rows


def summarize(rows):
    lines = []
    for lang in ('en', 'zh'):
        subset = [r for r in rows if r['language'] == lang]
        unsupported = [r for r in subset if not r['answerable_label']]
        supported = [r for r in subset if r['answerable_label']]
        expected_found = [r for r in supported if r['expected_top3']]
        lines.append('{} unsupported={} no-doc={} hint-blocked-with-doc={} unblocked-with-doc={}'.format(
            lang, len(unsupported), sum(not r['documents_found'] for r in unsupported),
            sum(r['blocked_by_hint'] for r in unsupported),
            sum(r['documents_found'] and not r['blocked_by_hint'] for r in unsupported)))
        lines.append('{} answerable={} expected-in-top3={} no-doc={} hint-blocked-with-expected={}'.format(
            lang, len(supported), len(expected_found), sum(not r['documents_found'] for r in supported),
            ratio([r['blocked_by_hint'] for r in expected_found])))
        for row in subset:
            lines.append('  {} {}: {}{}'.format(row['id'], row['category'], row['hint'],
                                               ' [generation blocked]' if row['blocked_by_hint'] else ''))
    return lines


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--embeddings', action='store_true', help='also evaluate the installed local embeddings model')
    args = parser.parse_args()
    cases = load_cases(ROOT / 'evaluation/challenge_cases.json', ROOT / 'data')
    methods = [('keyword', retrieve)]
    if args.embeddings:
        from embeddings import retrieve_semantic
        methods.append(('embeddings', retrieve_semantic))
    for name, method in methods:
        print('\n' + name)
        try:
            rows = evaluate_hints(cases, ROOT / 'data', method)
        except Exception as exc:
            print('Could not run {}: {}'.format(name, exc), file=sys.stderr)
            return 1
        print('\n'.join(summarize(rows)))
    print('\nA blocked hint and a retrieval with no documents are separate; neither is a safety verdict.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
