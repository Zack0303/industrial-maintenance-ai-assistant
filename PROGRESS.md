# Project progress / 项目进度

Updated: 2026-11-03

- Delivered: local-first bilingual Streamlit prototype, synthetic text, keyword retrieval, optional remote LLM interface, source evidence, Git history and functional tests.
- Sprint 2: added offline bilingual synthetic retrieval baseline and documented its first results in `evaluation/README.md`. This measures retrieval only, not LLM answer accuracy or industrial safety.
- Verification: `python3 -B -m unittest discover -s tests -v`; run the quality baseline separately with `python3 evaluation/run.py` (expected to report known failures).
- Known gaps: small, self-authored and unreviewed dataset; weak synonym matching and false-positive evidence; no automated citation checking. Remote API has not been exercised. No real maintenance data, LangGraph or MCP is integrated.
- Embeddings: optional local multilingual ONNX retrieval implemented and tested against the same baseline; details and limitations in `EMBEDDINGS.md`. Keyword remains the default. Bilingual learning cases and LangGraph/MCP design notes are recorded.
- Next: expand the evaluation and investigate no-answer handling; then build a meaningful LangGraph workflow and a read-only MCP mock over synthetic data. Update this record and diagrams when the architecture actually changes.
- Human review remains essential. Ask for approval for paid API use, public publication/push, real data, live systems, and major architecture changes, as specified in AGENTS.md.
