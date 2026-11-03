# Case 03: LangGraph and a direct workflow / 案例 03：LangGraph 与普通流程

## Business question / 业务问题

A technician asks about a pump. The system validates the question, retrieves synthetic evidence, and displays candidate passages for a person to assess. No model decides a repair action.

维修人员提出关于泵的问题。系统检查输入、检索模拟资料，并展示候选段落，供人判断。系统不决定如何维修。

## Two implementations / 两种实现

`run_direct` runs the steps in ordinary Python. `run_graph` describes the same steps as LangGraph nodes and conditional edges. They call the same retrieval function and return the same candidate passages and status for the example cases. The graph is useful for learning how explicit state and branches work; it adds a dependency and does not make a simple search more accurate.

`run_direct` 用普通 Python 顺序执行；`run_graph` 将相同步骤表达为 LangGraph 的节点和条件边。两个实现使用同一检索函数，对示例问题返回相同的候选资料和状态。图有助于学习明确的状态和分支，也增加了依赖；它不会自动提高检索准确率。

After installing `requirements-langgraph.txt`, run from the project root:

安装 `requirements-langgraph.txt` 后，在项目目录运行：

```bash
python -c "from pathlib import Path; from workflow_graph import run_direct,run_graph; q='pump vibration'; print('direct:', run_direct(q,'en',Path('data'))); print('graph:', run_graph(q,'en',Path('data')))"
```

## Observed branches / 已验证的分支

- `pump vibration` → `validate → retrieve → candidates`; source `pump.txt`, `review_status=not_reviewed`.
- `compressor` → `validate → retrieve → no_evidence`; no candidate passages.
- A retrieval error → `validate → retrieve → error`; it is distinct from no evidence.
- Empty input stops at validation. Chinese input selects `data/zh`.
- `pump maintenance interval` produces candidates even though none provides the interval: a graph cannot decide evidence sufficiency just from a nonempty list.

- `pump vibration` → 检查输入 → 检索 → 候选资料，来源为 `pump.txt`，状态为未审核。
- `compressor` → 检查输入 → 检索 → 无证据。
- 检索报错和无证据是不同分支；空输入停在输入检查；中文问题检索 `data/zh`。
- 询问泵维修周期时仍有候选资料，虽然资料不包含周期：有候选资料不等于证据充分。

This comparison invokes the graph without MCP; the graph can now optionally call the mock MCP tool. The graph uses no remote model, persistence, interrupt, or actual in-app human approval. Human review happens outside this flow; `not_reviewed` is a label, not a completed review. The cases are synthetic and do not validate real maintenance behavior.

这个对比未调用 MCP；现在工作流可选调用模拟 MCP。该图不调用远程模型，也没有持久化、中断恢复或系统内人工审批。人工审核发生在流程之外；`not_reviewed` 是标记，不表示已完成审核。模拟案例不能验证真实维修行为。
