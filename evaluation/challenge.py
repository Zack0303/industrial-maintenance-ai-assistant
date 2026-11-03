"""Run the separate synthetic challenge set; no remote calls."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from evaluation.run import evaluate, ratio
from qa import retrieve


def load_cases(path, data_root):
    """Validate IDs and expected paragraph anchors before measuring retrieval."""
    cases = json.loads(Path(path).read_text(encoding='utf-8'))
    seen = set()
    for case in cases:
        if case['id'] in seen or case['language'] not in ('en', 'zh') or not case['question'].strip():
            raise ValueError('Invalid or duplicate case: {}'.format(case.get('id')))
        seen.add(case['id'])
        source, anchor = case['expected_source'], case['expected_text']
        if (source is None) != (anchor is None):
            raise ValueError('Expected source and anchor must both be present or absent')
        if source is not None:
            if Path(source).name != source or not anchor:
                raise ValueError('Invalid source or anchor: {}'.format(case['id']))
            directory = data_root / 'zh' if case['language'] == 'zh' else data_root
            paragraphs = (directory / source).read_text(encoding='utf-8').strip().split('\n\n')
            if sum(anchor in p for p in paragraphs) != 1:
                raise ValueError('Expected anchor must match exactly one paragraph: {}'.format(case['id']))
    return cases


def summarize(rows):
    """Report per-language positive hits and no-evidence retrieval, not answer correctness."""
    lines = []
    for lang in ('en', 'zh'):
        subset = [r for r in rows if r['language'] == lang]
        positives = [r for r in subset if r['top1'] is not None]
        negatives = [r for r in subset if r['top1'] is None]
        lines.append('{} top-1 {} | top-3 {} | no-result for unsupported {}'.format(
            lang, ratio([r['top1'] for r in positives]), ratio([r['top3'] for r in positives]),
            ratio([r['passed'] for r in negatives])))
        for category in sorted({r['category'] for r in subset}):
            group = [r for r in subset if r['category'] == category]
            lines.append('  {}: {}'.format(category, ratio([r['passed'] for r in group])))
    return lines


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--embeddings', action='store_true', help='also run locally installed embeddings')
    args = parser.parse_args()
    cases = load_cases(ROOT / 'evaluation/challenge_cases.json', ROOT / 'data')
    methods = [('keyword', retrieve)]
    if args.embeddings:
        from embeddings import retrieve_semantic
        methods.append(('embeddings', retrieve_semantic))
    for name, method in methods:
        print('\n' + name)
        try:
            rows = evaluate(cases, ROOT / 'data', method)
        except Exception as exc:
            print('Evaluation could not run: {}'.format(exc), file=sys.stderr)
            return 1
        print('\n'.join(summarize(rows)))
        for r in rows:
            if not r['passed']:
                print('  FAIL {} ({}): {}'.format(r['id'], r['category'], '; '.join(r['returned']) or '(no result)'))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
