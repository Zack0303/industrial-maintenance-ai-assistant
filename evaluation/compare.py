"""Side-by-side offline comparison; model must be downloaded explicitly first."""
from pathlib import Path
import json
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from evaluation.run import evaluate, ratio
from embeddings import retrieve_semantic, EmbeddingUnavailable
from qa import retrieve


def main():
    cases = json.loads((ROOT / 'evaluation/cases.json').read_text(encoding='utf-8'))
    for name, retriever in [('keyword', retrieve), ('embedding', retrieve_semantic)]:
        try:
            rows = evaluate(cases, ROOT / 'data', retriever)
        except EmbeddingUnavailable as exc:
            print('{} unavailable: {}'.format(name, exc))
            return 1
        print(name)
        for lang in ('en', 'zh'):
            subset = [r for r in rows if r['language'] == lang]
            positives = [r for r in subset if r['top1'] is not None]
            negatives = [r for r in subset if r['top1'] is None]
            print('{} top-1 {} top-3 {} no-match {}'.format(lang, ratio([r['top1'] for r in positives]), ratio([r['top3'] for r in positives]), ratio([r['passed'] for r in negatives])))
        for r in rows:
            if not r['passed']:
                print('  FAIL {}: {}'.format(r['id'], '; '.join(r['returned']) or '(no result)'))
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
