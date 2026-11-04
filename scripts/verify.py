"""Offline tests plus a small, explicitly limited retrieval regression check."""
from pathlib import Path
import importlib.util
import json
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from evaluation.run import evaluate
from qa import retrieve

# Minimum counts from the documented 2026-11-03 keyword baseline. The six
# answerable and two unanswerable examples per language are synthetic.
BASELINE = {'en': (5, 5, 1), 'zh': (6, 6, 2)}
EXPECTED_IDS = {'{}-{:02d}'.format(lang, i) for lang in ('en', 'zh') for i in range(1, 9)}


def metrics(rows, lang):
    subset = [r for r in rows if r['language'] == lang]
    positives = [r for r in subset if r['top1'] is not None]
    negatives = [r for r in subset if r['top1'] is None]
    return (sum(r['top1'] for r in positives), sum(r['top3'] for r in positives),
            sum(r['passed'] for r in negatives), len(positives), len(negatives))


def show(name, rows):
    print('\n{}:'.format(name), flush=True)
    for lang in ('en', 'zh'):
        a, b, c, positive, negative = metrics(rows, lang)
        print('  {} top-1 {}/{}; top-3 {}/{}; correct no-match {}/{}'.format(
            lang, a, positive, b, positive, c, negative), flush=True)
    failures = [r['id'] for r in rows if not r['passed']]
    print('  Cases not meeting top-1/no-match: {}'.format(', '.join(failures) or 'none'), flush=True)


def main():
    print('Offline verification: functional tests', flush=True)
    suite = unittest.defaultTestLoader.discover(str(ROOT / 'tests'))
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    print('\nTests: {} run; {} skipped; {} failed; {} errors.'.format(
        result.testsRun, len(result.skipped), len(result.failures), len(result.errors)), flush=True)
    for test, reason in result.skipped:
        print('  SKIPPED {}: {}'.format(test.id(), reason), flush=True)
    ok = result.wasSuccessful()

    cases = json.loads((ROOT / 'evaluation/cases.json').read_text(encoding='utf-8'))
    ids = [case['id'] for case in cases]
    if len(ids) != len(EXPECTED_IDS) or set(ids) != EXPECTED_IDS:
        print('ERROR: baseline case IDs changed; review and version the benchmark before updating thresholds.', flush=True)
        return 1
    rows = evaluate(cases, ROOT / 'data', retrieve)
    show('Keyword baseline (not a safety or answer-quality test)', rows)
    for lang, minimum in BASELINE.items():
        a, b, c, positives, negatives = metrics(rows, lang)
        if (positives, negatives) != (6, 2) or any(actual < target for actual, target in zip((a, b, c), minimum)):
            print('REGRESSION {}: expected at least top-1 {}, top-3 {}, no-match {} with 6 answerable and 2 unanswerable cases.'.format(lang, *minimum), flush=True)
            ok = False
    print('Baseline floors checked; known individual failures are reported above, not treated as successful answers.', flush=True)

    model = ROOT / '.models' / 'multilingual-minilm'
    files = [model / 'tokenizer.json', model / 'onnx' / 'model_qint8_arm64.onnx']
    packages = ('numpy', 'onnxruntime', 'tokenizers')
    missing = [p for p in packages if importlib.util.find_spec(p) is None]
    if missing or not all(p.is_file() for p in files):
        print('Embedding comparison SKIPPED: missing {}{}.'.format(
            'packages ' + ', '.join(missing) if missing else '',
            ('; ' if missing else '') + 'local model files' if not all(p.is_file() for p in files) else ''), flush=True)
    else:
        try:
            from embeddings import retrieve_semantic
            semantic = evaluate(cases, ROOT / 'data', retrieve_semantic)
            show('Embedding comparison (descriptive only; no answerability guarantee)', semantic)
        except Exception as exc:
            print('ERROR: installed embedding comparison failed: {}: {}'.format(type(exc).__name__, exc), flush=True)
            ok = False
    from evaluation.challenge import load_cases
    from evaluation.guard_challenge import evaluate_hints, summarize
    challenge = load_cases(ROOT / 'evaluation/challenge_cases.json', ROOT / 'data')
    print('\nChallenge hint measurement (descriptive only):', flush=True)
    for line in summarize(evaluate_hints(challenge, ROOT / 'data', retrieve)):
        if line.startswith(('en unsupported=', 'en answerable=', 'zh unsupported=', 'zh answerable=')):
            print('  keyword ' + line, flush=True)
    verdict = 'FAILED' if not ok else ('passed with skipped tests (partial coverage)' if result.skipped else 'passed')
    print('\nVerification {}. No paid API or remote model was called.'.format(verdict), flush=True)
    return 0 if ok else 1


if __name__ == '__main__':
    raise SystemExit(main())
