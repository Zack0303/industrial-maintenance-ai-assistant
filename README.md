# Industrial Maintenance AI Assistant

A local-first learning prototype that helps a maintenance engineer find relevant document passages. Sprint 0 + 1 delivers a small vertical slice: synthetic text → keyword retrieval → source-labelled evidence, with optional remote LLM summarization. **This is not a diagnostic or repair authority.** A qualified person must verify evidence and follow site procedures and manufacturer documentation.

## Business process

```mermaid
flowchart TD
    A[Operator reports equipment abnormality] --> B[Technician records equipment and symptoms]
    B --> C[Search available maintenance documents]
    C --> D{Relevant evidence sufficient?}
    D -->|No| E[Collect information or escalate to engineer]
    E --> B
    D -->|Yes| F[Prepare evidence and possible summary]
    F --> G[Qualified engineer reviews sources]
    G --> H[Human decides next action under site procedures]
```

This prototype implements document search and evidence display only; escalation and decisions remain human activities. Work orders are not connected.

## Technical architecture: current and target

```mermaid
flowchart LR
    subgraph Current[Current: Sprint 0 + 1]
      U[User / Streamlit] --> K[Python keyword retrieval]
      T[Local synthetic text] --> K
      K --> E[Evidence and filenames]
      E --> U
      E -. explicit opt-in .-> L[Remote LLM API]
      L -. generated summary .-> U
    end
    subgraph Target[Possible future: not implemented]
      D[Approved documents] --> I[Chunking and embeddings index]
      Q[User] --> R[RAG retrieval and citations]
      I --> R
      R --> O[Optional orchestration: LangGraph]
      O --> M[Optional MCP integrations]
      M --> W[Authorized work-order system]
      O --> V[Evidence evaluation and human review]
    end
```

## Run locally

Requires Python 3.9+ and internet access for the one-time dependency installation. From this directory:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
streamlit run app.py
```

Choose **English** or **中文**. Enter `pump vibration` in English or `泵为什么会振动` in Chinese and select **Search / 搜索**. Each language searches its own synthetic documents. The result includes a synthetic pump paragraph and its filename. Try `compressor` for the no-evidence branch. Retrieval uses English word overlap or simple Chinese two-character overlap; unrelated shared words can produce imperfect matches and synonyms are not understood. No source found means no generation.

Run tests without third-party dependencies:

```bash
python3 -m unittest discover -s tests -v
```

### Optional remote generation

Default operation requires no key and makes no model API call. Only after you explicitly authorize paid API use, set `OPENAI_API_KEY` in your shell and optionally `OPENAI_MODEL`, start the app, and check the remote LLM box before searching. The default model identifier is `gpt-4o-mini`; availability and cost depend on your account. A request sends the question and retrieved passages to OpenAI and may incur charges. Never use confidential or real operational data without proper authorization and a suitable data agreement. The app does not automatically load `.env`. Missing keys and request failures fall back to local evidence. Generated citations and claims are not automatically validated; review them against the displayed passages. No remote request was made during this sprint.

## Data provenance and boundaries

`data/pump.txt` and `data/motor.txt` are original fictional examples written for this prototype, not manufacturer guidance, actual equipment history, or a benchmark. No real customer or operational data is included. Local `.txt` files are split on blank lines and shown with their filenames; no uploads or recursive folders are supported. Source documents are untrusted: prompt injection and false statements are possible, including in the LLM mode. The project has no authentication, authorization, audit log, safety validation, production deployment, or automated citation verification. Do not connect it to live machinery or use it to direct maintenance.

## Agile MVP and backlog

| Stage | Scope and acceptance |
|---|---|
| Sprint 0 + 1, current | Initialize repository, document business and architecture, search synthetic passages, show sources, no-match and missing-key handling, tests. |
| Next | Build a labelled evaluation set with domain expert review; measure retrieval precision/recall, unsupported answers, citation correctness, and no-answer behavior before adding capabilities. |
| Later | Compare chunking and embeddings with keyword baseline; add RAG and citation validation only if evaluation shows value. Consider LangGraph for justified multi-step workflows and MCP for controlled, read-only integrations. Add access controls, audit and data governance before real data. |

Definition of done for each sprint: a demonstrated user outcome, passing appropriate tests, reviewed data provenance and security boundaries, updated backlog, and both diagrams checked against actual behavior. Target components must stay visibly distinct from delivered functionality.

## Evaluation

Current automated checks cover matching and source display, no-match/empty input, missing or empty document directory, and preventing remote calls when key or evidence is absent. They are functional checks, not evidence of industrial accuracy. Future evaluation should use a versioned set of questions, expected sources and explicit unanswerable cases; report retrieval recall and citation accuracy, and have a qualified engineer assess unsupported or unsafe claims. Compare every change to this baseline before considering real use.

## Guide for AI contributors

Read `AGENTS.md` and this README first; inspect existing work and Git status before edits. Entry points: `app.py` (UI), `qa.py` (retrieval), `llm.py` (optional remote call), `data/` (synthetic examples), `tests/` (offline tests). Preserve local-first behavior, source visibility and the human decision boundary. Do not claim target components exist. Run the tests, update diagrams when behavior changes, and describe limitations and verification honestly. See `docs/` for the business, architecture and roadmap notes.

## 中文说明 / Chinese guide

本地优先的设备维修资料问答原型：选择中文后输入问题，系统检索中文模拟资料，显示原文和文件名。资料为虚构示例，回答必须由合格人员核对，不能作为维修指令。默认不调用网络模型；仅在明确授权费用、设置密钥并勾选后才会发送问题和检索内容。中文使用简单双字匹配，并非语义检索；中文和英文分别检索对应语言的资料，不自动翻译。

当前业务范围是异常描述 → 检索资料 → 展示证据 → 人工审核；工单系统和维修决策尚未接入。当前技术是 Streamlit + 本地文本 + 关键词检索 + 可选远程模型；向量检索、RAG 增强、LangGraph 和 MCP 是未来候选方案，未实现。
