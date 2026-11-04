# Project progress / 项目进度

Updated: 2026-11-03

- Delivered: local-first bilingual Streamlit prototype, synthetic text, keyword retrieval, optional remote LLM interface, source evidence, Git history and functional tests.
- Sprint 2: added offline bilingual synthetic retrieval baseline and documented its first results in `evaluation/README.md`. This measures retrieval only, not LLM answer accuracy or industrial safety.
- Verification: `python3 -B -m unittest discover -s tests -v`; run the quality baseline separately with `python3 evaluation/run.py` (expected to report known failures).
- Known gaps: small, self-authored and unreviewed dataset; weak synonym matching and false-positive evidence; no automated citation checking. Remote API has not been exercised. No real maintenance data is integrated; LangGraph can optionally call the local MCP mock; document and tool outcomes are separate.
- Embeddings: optional local multilingual ONNX retrieval implemented and tested against the same baseline; details and limitations in `EMBEDDINGS.md`. Keyword remains the default. Bilingual learning cases and LangGraph/MCP design notes are recorded.
- Next: expand the evaluation and investigate no-answer handling; then build a meaningful LangGraph workflow and a read-only MCP mock over synthetic data. Update this record and diagrams when the architecture actually changes.
- Human review remains essential. Ask for approval for paid API use, public publication/push, real data, live systems, and major architecture changes, as specified in AGENTS.md.

- LangGraph and MCP learning slice: optional graph routes document search and presents unreviewed candidates; a real local MCP stdio client discovers and calls a read-only fictional work-order tool separately in the UI. Tested with Python 3.12; no API or real system required. See learning cases 03 and 04. The mock tool can now be called within the graph, with distinct statuses and partial-failure tests. Next: evaluate evidence sufficiency and source consistency.

- Sprint 3: added 24 developer-authored bilingual challenge cases and a narrow maintenance-interval clue warning that pauses optional generation when no clue appears; no conclusion of sufficiency is made. Added `scripts/verify.py` for functional checks and a fixed keyword baseline; see `docs/verification.md`. The challenge exposed unsupported and mismatched-device questions returning candidates. No expert validation or paid model request.

- Sprint 4: added explicit equipment-ID mismatch hints and a filename-only citation syntax check. Matching identifiers or known citation filenames do not verify claims or safety. Fake transport and UI tests ran offline; the real remote LLM remains untested and unauthorized. Next evaluate hint behavior on the challenge set.

- Sprint 5: measured document hints on 24 synthetic challenge cases; in each method, only 3/6 English and 2/6 Chinese unsupported cases triggered a hint, with the remainder unblocked. This does not measure LLM responses or industrial safety. Fixed a workflow bug: blank or explicitly conflicting question/tool IDs block mock lookup and remote generation, preserving document evidence. The equipment check recognizes only a restricted ID format and does not validate returned MCP records. See `evaluation/GUARD_CHALLENGE.md` and learning case 08.

- Sprint 6: the mock MCP client validates equipment, response shape, counts, and exact known fictional fixtures. Real stdio and a fake instruction-bearing server were tested. This demo allowlist is not general prompt-injection protection, does not authenticate a server or stop forged empty results, and must change alongside fixtures. No real system connected.

- Sprint 7: added bilingual three-scenario demo and technology map, checked in Streamlit UI in both languages without a remote model. Documented Chinese single-character keyword limitations and English-only mock work-order observations. Remaining: independently authored expert-reviewed cases, robust evidence/ID assessment, citations and real-world governance; no real LLM calls were made.
