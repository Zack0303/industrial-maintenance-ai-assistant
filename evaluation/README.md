# Bilingual retrieval evaluation / 中英文检索评估

Run `python3 evaluation/run.py` from the project root. No network, model, API key or third-party dependencies are required.

`cases.json` contains 16 original questions and hand-labelled expected evidence derived from the project's fictional data: six answerable and two unanswerable cases per language, including direct and paraphrased wording. Each positive label identifies a source filename and a distinctive substring in the expected paragraph; this prevents another paragraph from the same file counting as correct. Labels are authored by the same project developer, not independently validated or reviewed by a maintenance expert. The set is tiny, intentionally illustrative, and not representative of industrial maintenance or a measure of safety. English and Chinese are evaluated against their respective language-specific documents; cross-language retrieval is not tested.

- **Top-1 / top-3:** fraction of answerable cases where the expected paragraph appears among the first 1 / 3 returned passages. This is hit rate, not full recall over all relevant evidence.
- **Correct no-match:** fraction of unanswerable questions with zero passages. It measures retrieval behavior only; the UI may still display unrelated evidence, and no LLM answer or refusal is evaluated.
- The runner reports failures without using failure as its exit code: this is a baseline, and current quality limitations are expected. Functional tests use `unittest` and fail normally.

## Recorded baseline — 2026-11-03

| Language | Top-1 | Top-3 | Correct no-match |
| --- | --- | --- | --- |
| English | 5/6 | 5/6 | 1/2 |
| 中文 | 6/6 | 6/6 | 2/2 |

English `en-05` ("electric drive overheating") retrieves nothing: it shares no useful terms with the motor paragraph. `en-08` ("pump maintenance interval") retrieves pump paragraphs despite no interval evidence. The high result on this small hand-written set is not proof of generalization; for example, shared identifiers or incidental words can create hits even when a paraphrase itself is not understood.

Keep the same data and cases when comparing approaches; record any changes and do not tune only to this small set. Before real-world use, expand and independently review cases, relevance labels, terminology and safety criteria with a qualified maintenance expert, and evaluate answer grounding and citation accuracy separately.
