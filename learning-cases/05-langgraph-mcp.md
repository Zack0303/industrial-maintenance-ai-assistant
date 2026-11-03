# Case 05: A workflow that consults a tool / 案例 05：让工作流查询工具

**Status: implemented and verified against synthetic examples on 2026-11-03.** / **状态：已实现并于 2026-11-03 使用模拟示例验证。**

## Business scenario / 业务场景

A technician asks about vibration on fictional equipment `P-101`. Two kinds of synthetic information can be useful: a document paragraph and a separate fictional work-order observation. Both are candidate evidence for a person to review, not a diagnosis or repair instruction.

维修人员询问虚构设备 `P-101` 的振动情况。两类模拟信息可能有帮助：维修文档段落与独立的模拟工单观察记录。两者都只是供人审核的候选证据，不是故障诊断或维修指令。

## What does each part do? / 每个技术做什么？

| Part / 部分 | Role / 作用 |
| --- | --- |
| Keyword or embeddings retrieval / 关键词或向量检索 | Select candidate passages from local synthetic documents / 从本地模拟文档中选出候选段落 |
| LangGraph | Express the workflow's state, steps and branches / 表达工作流的状态、步骤和分支 |
| MCP | Let a local client discover and call a separately running mock work-order tool through a standard protocol / 让本地客户端通过标准协议发现和调用独立运行的模拟工单工具 |
| Human reviewer / 人工审核 | Check each source and decide what additional information or action is appropriate / 核对各来源并决定是否需要更多信息或采取行动 |

An ordinary Python function could read the same in-memory mock records directly with less setup. MCP introduces a client/server interface and process overhead; LangGraph adds explicit workflow state and routing. These tools are independent and neither makes a document, model answer, or maintenance decision correct by itself.

普通 Python 函数也可以直接读取相同的内存模拟记录，设置更少。MCP 引入客户端／服务接口和进程开销；LangGraph 增加明确的工作流状态与路由。它们彼此独立，都不能自行保证文档、模型回答或维修决策正确。

## Evidence remains separate / 两类证据分别展示

- **Document candidate:** source filename and retrieved text, for example a paragraph from `pump.txt`. A returned passage can mention a pump without answering the question.
- **Mock work-order candidate:** source label, fictional record ID and observation; the record must remain clearly marked synthetic. It is a separate source and must not be presented as a real work order.
- **Review:** candidates remain unreviewed until a qualified person assesses them. A workflow label does not itself constitute an approval.

- **文档候选证据：**展示来源文件名及检索原文，例如 `pump.txt` 中的段落。段落提到泵，不代表它回答了问题。
- **模拟工单候选证据：**展示来源、虚构记录编号和观察描述，并明确标注为模拟数据。它是独立来源，不能冒充真实工单。
- **审核：**在合格人员检查之前，所有候选资料均未审核；工作流中的状态标记本身不等于批准。

## Verified cases / 已验证案例

| Case / 案例 | Expected behavior / 预期行为 |
| --- | --- |
| `P-101` with a pump question / 泵问题及设备编号 | Show matching document candidates separately from any synthetic mock record / 将匹配文档与模拟工单分别显示 |
| `P-999` / 未知设备 | Tool succeeds with no records; do not imply the tool failed / 工具成功但没有记录，不能说工具故障 |
| Invalid ID such as `../test` / 无效编号 | Report invalid input clearly / 清楚提示输入无效 |
| MCP service unavailable / MCP 服务不可用 | Report tool failure distinctly; preserve any document evidence / 明确报告工具故障，并保留已检索的文档证据 |
| No document match but a mock record / 无文档匹配但存在模拟工单 | Keep the two outcomes separate; do not invent supporting documents / 分开报告两种结果，不虚构文档证据 |

The automated tests exercise these cases, including real local MCP protocol calls and a simulated unavailable service. To reproduce, run `python -m unittest discover -s tests -p test_workflow_mcp.py -v` in the full environment. The UI was checked for matching evidence, empty records and invalid input. This small fictional example does not validate a real CMMS, answerability, citation correctness, or safety.

自动化测试覆盖这些情形，包括真实本地 MCP 协议调用和模拟服务故障。在完整环境中运行 `python -m unittest discover -s tests -p test_workflow_mcp.py -v` 可复现；界面也检查了匹配证据、无记录及无效输入。这个小型虚构示例不能验证真实维修管理系统、资料是否足以回答、引用正确性或安全性。
