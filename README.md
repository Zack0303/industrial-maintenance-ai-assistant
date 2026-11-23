# Industrial Maintenance AI Assistant

A local-first learning prototype that helps a maintenance engineer find relevant document passages. Sprint 0 + 1 delivers a small vertical slice: synthetic text → keyword or optional local embedding retrieval → source-labelled evidence, with optional LangGraph workflow and remote LLM summarization. An optional LangGraph node calls a local MCP mock for fictional work-order observations. **This is not a diagnostic or repair authority.** A qualified person must verify evidence and follow site procedures and manufacturer documentation.


**Current plan / Next steps:** [Project plan](docs/next-plan-zh.md) · [Synthetic ML anomaly experiment plan](docs/ml-anomaly-plan.md). The first isolated synthetic ML experiment was trained and evaluated; it failed to detect the six held-out events and is not integrated into the industrial report. An optional local model can select existing report observations without authoring new report text; four synthetic cases and one simulated-service UI run used an actual small local model. Selection can omit facts and remains unverified for real use; an earlier free-text experiment produced potentially misleading wording. See [experiment results](evaluation/ml/README.md).

**Business and technical walkthrough / 业务与技术讲解：** [当前进度快照](docs/status-2026-11-21-zh.md) · [中文演示与面试讲解](docs/industrial-mvp-walkthrough-zh.md) · [MVP 产品需求说明](docs/industrial-mvp-prd-zh.md)。

## Project status at a glance / 项目现状

**Goal / 目标：** Build a small end-to-end learning MVP that helps a maintenance professional find and review evidence. 以小规模模拟数据贯通维修资料查询、工单查询、证据展示和人工审核。

| Capability / 能力 | Status / 状态 |
|---|---|
| Bilingual UI, keyword and local embeddings / 双语界面、关键词和本地向量检索 | Implemented and tested / 已实现并测试 |
| LangGraph + read-only synthetic MCP work orders / 工作流与模拟工单 | Implemented and tested locally / 本地已实现并测试 |
| Document and equipment warnings / 文档与设备提示 | Narrow rules only; misses remain / 有限规则，仍有漏判 |
| LLM summary and citations / 模型摘要与引用 | Remote summary interface not exercised; a local model selected existing facts in four synthetic cases, with no semantic grounding guarantee / 远程摘要未实际调用；本地模型已在四个合成案例选择既有事实，语义可靠性未保证 |
| Human decision / Human review | Synthetic in-app review and local task implemented; simulated identity only. |
| Real maintenance use / 真实维修使用 | Not validated; fictional data only / 尚未验证，仅使用虚构资料 |

**本机模拟告警闭环：** [MQTT、Docker 与告警演示](docs/mqtt-docker-alarm-zh.md)。后台进程运行时保存告警和恢复；网页可标记已查看并一键调查。后台进程停止或电脑休眠时不监测。

**M2 synthetic slice / 合成接入：** [模拟 MQTT 与时序数据接入](docs/m2-data-pipeline.md) 已验证本机数据传输、去重、消费者断线排队与发布端无缓存数据缺失；覆盖的是受控模拟，并不保证生产断线不丢数。

**M1 delivered:** [Synthetic scene and data contracts](docs/m1-scene-contract.md); fixtures can feed the industrial data pipeline. Remaining work is tracked in the [MVP plan](docs/industrial-diagnostics-mvp.md).

**本地数据安全：** 启动脚本首次生成仅保存在本机、被 Git 忽略的模拟数据库密码；二进制实验模型和压缩轨迹不随仓库分发。旧版数据库卷不会删除，见 [演示说明](docs/quickstart-zh.md)。

**模型扩展评估：** [12 个合成选择/缺失案例与 7 例研究性自由文字](evaluation/industrial/results/2026-11-23-local-model-challenge-summary.md)。自由文字出现未受证据支持的时间和当前状态描述，未接入用户流程。

**最新端到端评估：** [7 个合成场景与本地模型](evaluation/industrial/results/2026-11-23-evaluation-summary.md) · [演示与面试讲解](docs/interview-demo-zh.md)。模型仅选择报告中既有观察，非已验证的根因诊断。

**分享版本验证：** [配置与完整合成集成检查](evaluation/industrial/results/2026-11-22-sharing-verification.md)；不包含机器学习二进制模型。

**公开数据候选：** [泵与轴承数据来源（待评估）](docs/public-datasets-candidates-zh.md)，仅记录链接，尚未下载或接入。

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

The preceding process describes the original document assistant. The separate industrial demo currently follows the synthetic process below; no real equipment or work-order system is connected.

```mermaid
flowchart LR
  A[Synthetic pump data] --> B[MQTT or OPC UA snapshot]
  B --> C[Governed time-series records]
  C --> AL[Background synthetic alarm]
  AL --> AH[Persisted alarm history]
  AH -->|Engineer opens| D[MCP and LangGraph investigation]
  C --> D
  D --> E[Evidence report and gaps]
  E --> F[Simulated human review]
  F -->|accept or modify| G[Local mock task]
  F -->|return| H[No task]
  G --> I[Simulated outcome]
```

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
      MLX[Offline synthetic ML experiment and bounded preview - not integrated]
      FIX[M1 offline synthetic fixtures and contract checks]
      LIVE[Current-time synthetic publisher] --> M2[MQTT adapter and governance]
      FIX --> M2
      M2 --> TS
      FIX --> M3[OPC UA synthetic snapshot and subscription]
      M3 --> TS
      AW[Local alarm worker] --> TS
      AW --> AH[(Synthetic alarm history)]
      M4[Industrial Streamlit] --> AH
      AH -. engineer opens .-> MG
      M4 --> MG
      MG --> MT[Read-only MCP tools]
      MT --> TS[(Synthetic time-series data)]
      MT --> RS[Read-only synthetic rule analysis]
      RS --> TS
      MG -. compare result and evidence .-> RS
      MT --> WH[Fictional work-order fixture and timestamp]
      MG --> REP[Evidence report]
      REP -. optional mock or local model, unverified .-> NARR[Separate explanation]
      REP --> REVIEW[Simulated human review]
      REVIEW --> TASK[Local mock task and outcome]
      K --> H[Limited interval / device-ID warnings]
      H --> E[Candidate evidence and filenames]
      E --> U
      E -. explicit opt-in .-> L[Remote LLM API]
      L -. generated summary .-> U
    end
    subgraph Target[Possible future: not implemented]
      BG[Production monitoring and notification]
      D[Approved documents] --> I[Chunking and scalable search index]
      Q[User] --> R[Improved RAG and citation checking]
      I --> R
      R --> O[Integrated multi-step workflow]
      O --> M[Controlled MCP integrations]
      M --> W[Authorized work-order system]
      O --> V[Evidence evaluation and human review]
    end
```

## Accepted expansion plan / 已接受的扩展计划

See [Industrial Diagnostics MVP](docs/industrial-diagnostics-mvp.md) for the business problem, two target diagrams, current/target gap table, data and tool contracts, and the two-week acceptance checklist. The current architecture above remains the delivered baseline; the linked diagrams describe future work.

M1 fixtures, an MQTT/TimescaleDB baseline, an OPC UA snapshot, an MCP/LangGraph investigation with a bounded fictional work-order lookup, and a simulated review/task loop are available locally. The investigation shows fixture provenance and a synthetic historical timestamp; history is not proof of a present cause. Continuous synthetic OPC UA subscription and reconnect have been tested; the latest synthetic regression and fresh-database demo are recorded in [acceptance evidence](evaluation/industrial/results/2026-11-21-final-acceptance.md). Business/user review and real-world validation remain pending.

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

M3 is in progress: local OPC UA snapshots and subscriptions feed the time-series database; reconnect and one cross-protocol scenario have been verified. See [M2 and M3 implementation notes](docs/m2-data-pipeline.md).

The separate industrial_app.py UI invokes a LangGraph workflow through read-only MCP tools, displays the deterministic evidence report and records simulated human review and mock tasks. The industrial slice uses no LLM and is not a production system. See [investigation notes](docs/industrial-investigation.md).

The industrial report now computes synthetic spike and frozen-reading candidates separately from device hypotheses. A six-scenario local data-flow regression and its limitations are recorded in [industrial evaluation](evaluation/industrial/README.md).

## Simple local industrial demo

Run `scripts/start_industrial_demo.sh` from the project directory after installing Docker Desktop and project dependencies. It starts local services, loads reproducible synthetic scenarios over MQTT and launches the separate industrial UI. See [Chinese quickstart](docs/quickstart-zh.md) for the demonstration, shutdown and limitations.
