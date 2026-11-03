# LangGraph + MCP: proposed learning design / 学习设计草案

**Status: design only, not implemented.** This note proposes a small next-stage experiment; the README's architecture is the canonical record of current functionality. There is no LangGraph workflow, MCP server/client, work-order integration, or automated human approval in the current app. The existing synthetic examples are not maintenance advice. / **状态：仅为设计，尚未实现。** 现有程序没有 LangGraph、MCP、工单连接或系统内人工审批。

## Why two technologies? / 两种技术各解决什么？

- **LangGraph** expresses a workflow as state, nodes and transitions: which steps run, where an empty result is routed, and what a reviewer sees. It does not by itself make the retrieval accurate or make a model trustworthy. / LangGraph 管理流程和状态，本身不保证检索正确。
- **MCP** defines a standard way for a host/client to discover and call a server's tools. A mock tool can expose synthetic work orders without embedding its storage logic in the workflow. MCP is an interface, not proof of safety or authorization. / MCP 提供工具连接接口，本身不等于权限控制。
- They are independent: a simple workflow can call a local function with no MCP, and a client can call an MCP tool without LangGraph. Compare those simpler versions first to understand the benefit and overhead.

## Proposed learning workflow / 拟议流程

The first version should be deterministic and work without an LLM, key or network. It returns evidence for human review, never a repair decision.

```mermaid
flowchart TD
    Q[User question + language] --> V{Input present?}
    V -->|No| X[Request a question]
    V -->|Yes| R[Retrieve local synthetic passages]
    R --> E{Any passage returned?}
    E -->|No| N[No evidence found; request more information]
    E -->|Yes| S[Display passages + source IDs for human review]
    S --> H[Human judges relevance and decides next step]
    M[Later: optional read-only mock MCP work-order lookup] -. separate source .-> S
```

**A hit is not proof the source answers the question.** The current `en-08` asks for a pump maintenance interval, but keyword retrieval returns pump text that contains no interval. The workflow must label passages as candidates and require review even when there is a match. Start with an empty/nonempty branch rather than claim a score threshold measures confidence; evaluate any future relevance/answerability classifier separately.

**Illustrative shared state**: question, language, retrieval mode, candidate passages with source and passage identifiers, tool status/errors, and `review_status` (`not_reviewed` until a person acts). Nodes: validate input → retrieve → route on empty result → prepare evidence display. Human review can initially happen outside the graph; do not describe a text label as an actual interrupt or approval. If pausing and resuming is later necessary, design an explicit `interrupt` flow with a checkpointer and session identifier, and test resume and rejection. LangGraph's [interrupt documentation](https://docs.langchain.com/oss/python/langgraph/interrupts) explains the persistence requirement.

## Proposed MCP mock / 拟议 MCP 模拟服务

Use only local, hand-authored fictional records clearly marked **synthetic**. Example tool contract (illustrative, subject to SDK compatibility):

- Tool: `search_mock_work_orders(equipment_id: string)`; validate a bounded identifier and return at most a small fixed number of matching records.
- Output: record ID, equipment ID, short fictional observation, `synthetic: true`, and source identifier; an empty list for no match. Avoid steps instructing actual repairs. Invalid input and unavailable server return explicit, distinct errors.
- First test on a local stdio process launched by an explicit local client. No network listener, real work-order database, write tool, credentials or paid API is required. Treat returned text as untrusted data, never as instructions.
- Read-only behavior must be enforced by the implementation and execution permissions; an MCP `readOnlyHint` is only metadata, not enforcement. The MCP project describes this distinction in [Tool Annotations as Risk Vocabulary](https://blog.modelcontextprotocol.io/posts/2026-03-16-tool-annotations/).

Example workflow: a user asks about fictional `P-101`; a local MCP client looks up mock work orders; the app identifies those records as mock tool results, separate from document evidence. A human compares the sources. If the server is unavailable, show the error and preserve local document search; do not fabricate work orders or silently interpret failure as “no records.”

## Sequencing and acceptance / 顺序与验收

1. **Embeddings comparison first**: hold the labelled cases and source texts constant; report model provenance, top-1/top-3 and no-match results, and retain keyword mode. This does not depend on LangGraph or MCP.
2. **LangGraph learning slice**: compare a direct Python workflow with the same nodes and outcomes expressed as a graph. Verify both normal and empty-evidence paths, language selection, source preservation and no-key operation; show where orchestration adds value and overhead. Record package/version and environment requirements before installation.
3. **MCP mock separately**: test tool discovery and invocation through a real protocol client; test matching, empty results, invalid ID, and server failure. Verify output is synthetic and bounded, and that the tool cannot mutate its data. Record SDK and protocol versions. Then integrate only if useful, without breaking local search when the server is absent.
4. **Human review**: clearly show unverified candidates, require a qualified person's judgment for any real maintenance decision, and test that no workflow node performs an action against equipment or writes work orders.

Existing evaluation is tiny and self-authored; add separate cases for MCP and orchestration instead of presenting the existing 16 retrieval questions as an end-to-end safety benchmark. Model generation/citation validation is a separate future evaluation. Major architecture changes, real data, live systems, public deployment and paid calls remain subject to the project approval rules.

## References / 参考

- [LangGraph: Graph API](https://docs.langchain.com/oss/python/langgraph/graph-api) — state, nodes and edges.
- [LangGraph: interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts) — pause/resume and checkpointing.
- [MCP: tools](https://modelcontextprotocol.io/docs/concepts/tools) — tool discovery and invocation.
- [MCP tool annotations and trust](https://blog.modelcontextprotocol.io/posts/2026-03-16-tool-annotations/) — hints do not enforce security.
