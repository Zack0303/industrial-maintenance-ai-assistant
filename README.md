# Industrial Maintenance AI Assistant

A local-first learning prototype that helps a maintenance engineer find relevant document passages. Sprint 0 + 1 delivers a small vertical slice: synthetic text → keyword or optional local embedding retrieval → source-labelled evidence, with optional LangGraph workflow and remote LLM summarization. An optional LangGraph node calls a local MCP mock for fictional work-order observations. **This is not a diagnostic or repair authority.** A qualified person must verify evidence and follow site procedures and manufacturer documentation.


## Project status at a glance / 项目现状

**Goal / 目标：** Build a small end-to-end learning MVP that helps a maintenance professional find and review evidence. 以小规模模拟数据贯通维修资料查询、工单查询、证据展示和人工审核。

| Capability / 能力 | Status / 状态 |
|---|---|
| Bilingual UI, keyword and local embeddings / 双语界面、关键词和本地向量检索 | Implemented and tested / 已实现并测试 |
| LangGraph + read-only synthetic MCP work orders / 工作流与模拟工单 | Implemented and tested locally / 本地已实现并测试 |
| Document and equipment warnings / 文档与设备提示 | Narrow rules only; misses remain / 有限规则，仍有漏判 |
| LLM summary and citations / 模型摘要与引用 | API interface and mock tests only; no real model call or grounding validation / 仅实现接口与模拟测试，尚未验证真实模型回答 |
| Human decision / 人工决策 | Human reviews outside the app; no in-app approval workflow / 系统外人工审核，未实现系统内审批 |
| Real maintenance use / 真实维修使用 | Not validated; fictional data only / 尚未验证，仅使用虚构资料 |

**Next / 下一步：** complete the evidence → generated summary → citations → human-review learning slice using an explicitly authorized model or a suitable local model; evaluate unsupported answers before considering real data. 补齐并评估摘要与来源链路，之后再考虑真实数据。

**Explore / 开始：** [Bilingual demo / 双语演示](docs/DEMO.md) · [Learning cases / 学习案例](learning-cases/README.md) · [Evaluation / 评估结果](evaluation/README.md) · [Progress / 项目进度](PROGRESS.md)

## Business process

```mermaid
flowchart TD
    A[Operator reports equipment abnormality] --> B[Technician records equipment and symptoms]
    B --> C[Search available maintenance documents]
    B --> W[Optionally inspect simulated work orders]
    C --> D{Relevant evidence sufficient?}
    W --> D
    D -->|No| E[Collect information or escalate to engineer]
    E --> B
    D -->|Yes| F[Prepare evidence and possible summary]
    F --> G[Qualified engineer reviews sources]
    G --> H[Human decides next action under site procedures]
```

This prototype searches synthetic documents and, optionally, fictional mock work orders; escalation and decisions remain human activities. No real work-order system is connected.

## Technical architecture: current and target

```mermaid
flowchart LR
    subgraph Current[Current local prototype]
      U[User / Streamlit] --> G[Optional LangGraph workflow]
      G --> K[Keyword or optional local embeddings]
      U --> K
      G -. explicit ID and conflict check .-> MC[Local MCP client]
      U -. separate lookup .-> MC
      MC --> MS[Read-only fictional work-order tool]
      T[Local synthetic text] --> K
      K --> H[Limited interval / device-ID warnings]
      H --> E[Candidate evidence and filenames]
      E --> U
      E -. explicit opt-in .-> L[Remote LLM API]
      L -. generated summary .-> U
    end
    subgraph Target[Possible future: not implemented]
      D[Approved documents] --> I[Chunking and scalable search index]
      Q[User] --> R[Improved RAG and citation checking]
      I --> R
      R --> O[Integrated multi-step workflow]
      O --> M[Controlled MCP integrations]
      M --> W[Authorized work-order system]
      O --> V[Evidence evaluation and human review]
    end
```

## Run locally

The base app supports Python 3.9+. For all learning features including MCP, use Python 3.10+ (tested with Python 3.12) and internet access for the one-time dependency installation. From this directory:

```bash
python3.12 -m venv .venv-full
source .venv-full/bin/activate
python -m pip install -r requirements.txt -r requirements-embeddings.txt -r requirements-langgraph.txt -r requirements-mcp.txt
python scripts/download_embedding_model.py  # skip if the local model is already present
streamlit run app.py
```

Choose **English** or **中文**. Enter `pump vibration` in English or `泵为什么会振动` in Chinese and select **Search / 搜索**. Each language searches its own synthetic documents. The result includes a synthetic pump paragraph and its filename. Try `compressor` for the no-evidence branch. Retrieval uses English word overlap or simple Chinese two-character overlap; unrelated shared words can produce imperfect matches and synonyms are not understood. No source found means no generation. Narrow maintenance-interval and explicit equipment-ID checks can warn and pause remote generation; the graph also checks explicit question IDs against the mock lookup input; they are not general answerability or safety checks (see `docs/evidence-hints.md`). Optional LangGraph shows validation, retrieval and routing steps; its candidates remain unreviewed. In graph mode, optionally check the MCP work-order box and enter an equipment ID such as `P-101` to display fictional work orders alongside document evidence. The independent MCP panel remains available. This demo accepts only two exact fictional work-order fixtures; unexpected tool data is an error. This restriction is not general-purpose security. There is no real work-order system.

Run the offline verification in the full environment (optional integrations are reported if skipped; known retrieval misses are reported):

```bash
python -B scripts/verify.py
```

### Optional remote generation

Default operation requires no key and makes no model API call. Only after you explicitly authorize paid API use, set `OPENAI_API_KEY` in your shell and optionally `OPENAI_MODEL`, start the app, and check the remote LLM box before searching. The default model identifier is `gpt-4o-mini`; availability and cost depend on your account. A request sends the question and retrieved passages to OpenAI and may incur charges. Never use confidential or real operational data without proper authorization and a suitable data agreement. The app does not automatically load `.env`. Missing keys and request failures fall back to local evidence. A filename-only checker flags missing or unknown `.txt` citations; it does not verify that claims are supported. Review all claims against the displayed passages. No remote request was made during this sprint.

## Data provenance and boundaries

`data/pump.txt` and `data/motor.txt` are original fictional examples written for this prototype, not manufacturer guidance, actual equipment history, or a benchmark. No real customer or operational data is included. Local `.txt` files are split on blank lines and shown with their filenames; no uploads or recursive folders are supported. Source documents are untrusted: prompt injection and false statements are possible, including in the LLM mode. The project has no authentication, authorization, audit log, safety validation, production deployment, or automated citation verification. Do not connect it to live machinery or use it to direct maintenance.

## Agile MVP and backlog

| Stage | Scope and acceptance |
|---|---|
| Sprint 0 + 1, current | Initialize repository, document business and architecture, search synthetic passages, show sources, no-match and missing-key handling, tests. |
| Sprint 3 | Add a 24-case synthetic challenge set, narrow interval-clue warning and repeatable offline verification; all candidate evidence remains unverified. |
| Sprint 4 | Warn on some explicit equipment-ID conflicts; check generated filename references mechanically using offline fake-response tests. |
| Sprint 5 | Measure limited hints on the 24-case challenge and block mock lookups when explicit question and equipment IDs conflict. |
| Sprint 6 | Validate synthetic MCP responses against bounded fixtures, with real stdio and simulated untrusted-server tests. |
| Sprint 7 | Add a bilingual guided demo and technical learning map, checked against the actual UI. |
| Next | Improve independently authored evaluation, answerability, and source checking; seek expert review. |
| Later | Improve chunking and embeddings against the baseline; add citation validation only if evaluation shows value. Extend LangGraph and MCP only for justified workflows and controlled, read-only integrations. Add access controls, audit and data governance before real data. |

Definition of done for each sprint: a demonstrated user outcome, passing appropriate tests, reviewed data provenance and security boundaries, updated backlog, and both diagrams checked against actual behavior. Target components must stay visibly distinct from delivered functionality.

## Evaluation

Run `python3 evaluation/run.py` for a versioned, offline bilingual retrieval baseline. Sixteen author-created synthetic cases include direct wording, paraphrases and unanswerable questions. For answerable questions, top-1 and top-3 measure whether the expected *paragraph* occurs in the first one or three results; for unanswerable questions, correct no-match means no passages returned. See `evaluation/README.md` for the recorded result and limitations, including a separate 24-case synthetic challenge set. These cases and labels were written by the developer based on the same synthetic texts, have not been reviewed by a maintenance expert, and are not evidence of industrial accuracy. They test retrieval, not model answers, citation faithfulness, or safety.

## Guide for AI contributors

Read `AGENTS.md` and this README first; inspect existing work and Git status before edits. Entry points: `app.py` (UI), `qa.py` (keyword retrieval), `embeddings.py` (optional local semantic retrieval), `workflow_graph.py` (optional graph), `mock_mcp/` (fictional MCP tool), `llm.py` (optional remote call), `data/` (synthetic examples), `tests/` (offline tests). Preserve local-first behavior, source visibility and the human decision boundary. Do not claim target components exist. Run the tests, update diagrams when behavior changes, and describe limitations and verification honestly. See `docs/` for the business, architecture and roadmap notes.

## 中文说明 / Chinese guide

本地优先的设备维修资料问答原型：选择中文后输入问题，系统检索中文模拟资料，显示原文和文件名。资料为虚构示例，回答必须由合格人员核对，不能作为维修指令。默认不调用网络模型；仅在明确授权费用、设置密钥并勾选后才会发送问题和检索内容。中文使用简单双字匹配，并非语义检索；中文和英文分别检索对应语言的资料，不自动翻译。

当前业务范围是异常描述 → 检索模拟文档及可选模拟工单 → 分别展示候选证据 → 人工审核；真实工单系统和维修决策尚未接入。当前技术包括 Streamlit、本地关键词与向量检索、LangGraph 流程、模拟 MCP 工单查询及可选远程模型。LangGraph 可选择调用 MCP；引用自动校验尚未实现。向量模式会返回最相近段落，即使资料没有答案。系统对部分维修周期问题和明确设备编号冲突提供提示；工作流也检查问题编号与模拟工单输入编号。引用检查只能核对文件名，均不能判断证据是否充分。

## Next learning milestones / 后续学习里程碑

1. **Embeddings / 语义向量检索**：已实现本地可选检索，并在同一模拟题集比较；模型安装和结果见 `EMBEDDINGS.md`。
2. **LangGraph / 工作流编排**：已实现输入检查、检索和有无候选证据的分支，供学习流程状态；候选结果仍需人工审核。
3. **MCP / 工具连接**：已实现本地只读模拟工单工具，支持独立查询及在 LangGraph 中调用；尚未连接真实工单系统。

进展和验证记录见 `PROGRESS.md`。后续需评估证据充分性、来源一致性及更复杂的错误场景。

## Demo / 演示

See [the bilingual guided demo](docs/DEMO.md) for three hands-on scenarios. / 三个中英文操作场景见[演示指南](docs/DEMO.md)。

## Learning cases / 学习案例

See `learning-cases/README.md` for bilingual, reproducible examples comparing retrieval methods and explaining why a relevant passage is not necessarily an answer. See `docs/langgraph-mcp-design.md` for implemented and proposed workflow and mock-tool boundaries.
