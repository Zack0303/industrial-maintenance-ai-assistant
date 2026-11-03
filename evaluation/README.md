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

## Separate challenge set / 独立挑战题集

Run `python -B evaluation/challenge.py` for keyword retrieval or `python -B evaluation/challenge.py --embeddings` for both approaches in the full environment (the optional local model must already exist). The command validates each expected passage anchor before running and reports scores by language and category. The original `cases.json` remains unchanged. Runner exit code 0 means the measurement ran, **not** that the system passed a safety threshold.

`challenge_cases.json` adds 24 new questions: per language, six answerable (three direct, three paraphrased) and six unsupported (missing facts, a wrong equipment ID, or a request for an unsupported action). These are synthetic, manually written and labelled by the project developer with knowledge of the same three source paragraphs. This is a separate challenge set, **not an independent blind holdout**: the authors know the documents and previous baseline. It is not expert reviewed, representative, or a safety benchmark. The dataset tests individual-language retrieval only, not the graph, MCP, source attribution in generated answers, or whether a human would correctly judge a candidate.

As of 2026-11-03, using the same local model revision and retrieval implementations as `EMBEDDINGS.md`:

| Method | English top-1 / top-3 | Chinese top-1 / top-3 | English unsupported with zero returned | Chinese unsupported with zero returned |
| --- | --- | --- | --- | --- |
| Keyword | 5/6 / 5/6 | 6/6 / 6/6 | 0/6 | 0/6 |
| Local embeddings | 6/6 / 6/6 | 6/6 / 6/6 | 0/6 | 0/6 |

The positive metric checks for the one labelled paragraph; the unsupported metric is simply **whether the retriever returned nothing**, not whether a later response would correctly reject the question. A search engine may appropriately return a related but non-answering document; failure here highlights that returning candidates cannot by itself prove answerability or the right equipment. The wrong-ID examples show the current methods may return `P-101` evidence when asked about `P-999`. Neither system checks that candidates answer the question or correspond to its specified equipment. Model and API output have not been evaluated.

For future comparison, keep both question sets, source text and labels unchanged, record exact retrieval version and model, and distinguish any newly tuned development cases from independently designed expert-reviewed evaluation cases. The denominators are too small to interpret scores as production accuracy.
