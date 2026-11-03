"""Offline, deterministic retrieval baseline; no model calls or third-party packages."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from qa import retrieve  # noqa: E402


def evaluate(cases, data_root, retriever=retrieve):
    rows = []
    for case in cases:
        path = data_root / 'zh' if case['language'] == 'zh' else data_root
        passages = retriever(case['question'], path, limit=3)
        expected = case['expected_source']
        def matches(p):
            return p.source == expected and case['expected_text'] in p.text
        if expected is None:
            passed = not passages
            top1 = top3 = None
        else:
            top1 = bool(passages and matches(passages[0]))
            top3 = any(matches(p) for p in passages)
            passed = top1
        rows.append({'id': case['id'], 'language': case['language'], 'category': case['category'],
                     'passed': passed, 'top1': top1, 'top3': top3,
                     'returned': [p.source + ': ' + p.text[:65].replace('\n', ' ') for p in passages]})
    return rows


def ratio(items):
    return '{}/{}'.format(sum(items), len(items)) if items else 'n/a'


def main():
    cases = json.loads((ROOT / 'evaluation/cases.json').read_text(encoding='utf-8'))
    rows = evaluate(cases, ROOT / 'data')
    print('Keyword retrieval baseline (synthetic cases, not an industrial benchmark)')
    for lang in ('en', 'zh'):
        subset = [r for r in rows if r['language'] == lang]
        answerable = [r for r in subset if r['top1'] is not None]
        no_answer = [r for r in subset if r['top1'] is None]
        print('{}: top-1 {} | top-3 {} | correct no-match {}'.format(
            lang, ratio([r['top1'] for r in answerable]), ratio([r['top3'] for r in answerable]),
            ratio([r['passed'] for r in no_answer])))
    for row in rows:
        if not row['passed']:
            print('FAIL {} ({}): {}'.format(row['id'], row['category'], '; '.join(row['returned']) or '(no result)'))
    print('Note: top-1 failures can still succeed in top-3; no-match means no retrieved passage, not LLM refusal.')


if __name__ == '__main__':
    main()
