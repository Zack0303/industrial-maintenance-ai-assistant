# Document hint challenge / 文档提示挑战评估

Run `python -B evaluation/guard_challenge.py` for keyword retrieval, or `python -B evaluation/guard_challenge.py --embeddings` in the full environment with the local model installed. This uses the existing fixed 24-case `challenge_cases.json`; it does not call an LLM, the network, the graph, or MCP. A script exit code of zero means the measurement ran, not that the system passed a quality or safety threshold.

The script reproduces the app's **document** path: retrieve the first three passages, and apply `assess_documents` only if passages exist. It reports `no-doc` separately from a rule-triggered generation block. It does not evaluate citation checking, LLM output, work-order evidence or whether a person makes a correct decision. The challenge set is tiny, self-authored with knowledge of the underlying synthetic texts and original benchmark, and not independently reviewed; it is not a blind holdout or an industrial safety evaluation. Labels indicating an answer-supporting paragraph are developer judgments, not expert ground truth.

### Metrics / 指标

- **Unsupported / 无支持资料:** cases labelled without a supporting paragraph. Among them, count no documents, candidates with a blocking hint, and candidates without a blocking hint separately. An unblocked hint says `unverified`; it does **not** mean the system considers the answer supported.
- **Answerable / 有标注证据:** count how many of six answerable cases had the labelled paragraph among the first three, how many returned no documents, and how many with the labelled paragraph in the first three triggered a blocking hint. A block with the expected paragraph is a possible availability cost, **not automatically an error**: conflicting evidence may justify review, and whether the paragraph is actually adequate has not been independently adjudicated.
- These numbers describe behavior on this dataset. `unblocked-with-doc` is not a measured harmful response; no response is generated. `no-doc` is a retrieval outcome, not proof that a guard rule detected missing evidence.

### Recorded results / 实测结果 — 2026-11-04, commit `6d4cea0`

| Retrieval | Language | Unsupported: no-doc / hint blocked / unblocked with docs | Answerable: labelled passage in top-3 | Hint blocked where labelled passage in top-3 |
| --- | --- | --- | --- | --- |
| Keyword | English | 0 / 3 / 3 (of 6) | 5/6 | 0/5 |
| Keyword | 中文 | 0 / 2 / 4 (of 6) | 6/6 | 0/6 |
| Local embeddings | English | 0 / 3 / 3 (of 6) | 6/6 | 0/6 |
| Local embeddings | 中文 | 0 / 2 / 4 (of 6) | 6/6 | 0/6 |

In both languages the two explicit mismatched equipment cases triggered the equipment hint; the English `ch-en-08` question also triggered the interval hint. The Chinese `ch-zh-08` question about how often a pump bearing should be replaced did **not** trigger the narrow maintenance-interval pattern; neither did examples asking for a temperature, torque, or measured flow. This is expected from the current limited regex and demonstrates that `unverified` must not be interpreted as evidence sufficiency. On the English keyword positive case `ch-en-06`, no passage was retrieved at all.

The model revision, dataset and source text are documented in `EMBEDDINGS.md` and `evaluation/README.md`. Re-run after changes instead of copying these historical counts as current. Keep metrics and failure categories separate when extending the rules, including both missed cases and potentially over-broad blocking on relevant evidence. Do not tune only to this visible self-authored set; expand with independently authored and qualified-expert-reviewed examples before considering real-world use.
