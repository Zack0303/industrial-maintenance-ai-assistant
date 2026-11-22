# Roadmap

## Current execution order (2026-11-19)

The current plan is [next-plan-zh.md](next-plan-zh.md). At the user’s request the first isolated synthetic ML experiment was trained before the joint review; it missed 6/6 held-out events and is not integrated. See [experiment](../evaluation/ml/README.md). MVP acceptance and a joint business/technical review remain open; local synthetic background polling, persisted alarm history, simulated acknowledgement and opening investigations are implemented; production resilience, notifications and LLM/Skill enhancements remain future options. See [the alarm demo](mqtt-docker-alarm-zh.md).

- Sprint 0 + 1: local synthetic document QA, keyword retrieval, optional generation, source evidence, tests and documentation.
- Current extension: optional local embeddings and a small synthetic keyword comparison. Next: expand the cases and seek independent expert review; improve answerability and citation evaluation.
- Current learning slice: optional LangGraph routing with a read-only mock MCP lookup. Later, subject to evaluation and approval: improved RAG and citation validation, improve evaluation and consider controlled MCP integrations. Real data requires governance, access controls and review.

Each sprint checks both diagrams, tests and data provenance against the delivered behavior.


## Accepted next roadmap 2026-11-14

The older milestones above document the retrieval-first baseline. Continue with [Industrial Diagnostics MVP](industrial-diagnostics-mvp.md), the current accepted expansion plan.

- [x] M1 Scene, synthetic device registry, reproducible fixtures and data contracts. See [M1](m1-scene-contract.md).
- [ ] M2 MQTT ingestion, time-series storage and quality rules: controlled synthetic ingestion, replay, consumer reconnect and uncached publisher loss verified; broader production behavior and user review remain pending. See [M2](m2-data-pipeline.md).
- [ ] M3 OPC UA simulated source: local synthetic snapshot and subscription, status, missing-node and reconnect checks implemented; one sustained scenario compared with MQTT. More protocol and fault scenarios remain.
- [ ] M4 Bounded read-only tools, investigation workflow and evidence report: LangGraph, read-only MCP (including bounded window rule candidates and fictional work-order history) and deterministic report connected and locally tested; consistency comparison uses the same rule implementation, and broader independent evidence evaluation remains pending.
- [ ] M5 Synthetic in-app review and idempotent local mock tasks implemented and tested; wider acceptance pending.
- [ ] M6 Fault-injection regression and demo: six developer-authored scenarios passed the local MQTT-to-graph regression; a real MCP mismatched-manual test also passed; independent evaluation and full acceptance pending.

M2-M6 have partially implemented slices; full acceptance remains pending. M1 is an offline fixture and contract slice. Preserve the existing no-key offline path. Existing answerability and citation weaknesses remain evaluation requirements within M4/M6.
