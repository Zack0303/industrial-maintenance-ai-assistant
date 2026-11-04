# Three-minute bilingual demo / 三分钟双语演示

This local learning demo uses **fictional records only**. It finds candidate passages and simulated work orders; it does not diagnose equipment or direct repairs. A qualified person must review every source. / 这个本地学习演示只使用**虚构资料**。它展示候选文档和模拟工单，不诊断设备或指导维修；所有来源都需要合格人员审核。

## Start / 启动

From the project's root directory, use the full environment already set up for this demo:

在项目根目录中，使用已为演示建立的完整环境：

```bash
cd ~/Documents/Projects/AI/industrial-maintenance-ai-assistant
source .venv-full/bin/activate
streamlit run app.py
```

Open the local URL shown in the terminal, normally `http://localhost:8501`. If `.venv-full` does not exist or a dependency is missing, follow **Run locally** in [README](../README.md) to set it up. These scenarios use **Keyword**, not the embedding model; they need the Streamlit, LangGraph and MCP packages and the included local synthetic data. Installation may require internet access. No model download is necessary for these keyword examples. / 打开终端显示的本机地址，通常是 `http://localhost:8501`。若完整环境不存在或缺少依赖，按 [README 的运行说明](../README.md)安装。这些场景使用**关键词**而非向量模型；需要 Streamlit、LangGraph、MCP 和项目自带的模拟资料，安装依赖可能需要联网，但演示本身不需要下载向量模型。

**For all examples / 所有示例：** leave **Use remote LLM / 使用远程大模型** unchecked. Select **Keyword / 关键词**. No model is called. Set up each example from a fresh page or explicitly reset the options; the independent MCP panel at the bottom is separate from the workflow option near the top. / 不勾选远程大模型，选择关键词检索；这些示例不会调用模型。每个场景从刷新后的页面开始或手动重置选项；页面底部的独立 MCP 查询与上方工作流选项是两个入口。

## 1. Matching question and mock work order / 问题与模拟工单匹配

**中文步骤**

1. 在 **Language / 语言** 选择 **中文**，检索方法选择 **关键词**。
2. 勾选 **使用 LangGraph 工作流**，再勾选 **在工作流中查询模拟 MCP 工单**。
3. 在 **工作流设备编号** 填入 `P-101`；在 **请输入维修问题** 输入 `P-101 泵振动`；点击 **搜索**。

**English steps**

1. Select **English** and **Keyword**.
2. Check **Use LangGraph workflow**, then **Include synthetic MCP work orders in the workflow**.
3. Enter `P-101` in **Workflow equipment ID**, enter `P-101 pump vibration` as the question, and click **Search**.

**Expected / 预期：** workflow steps include `validate → retrieve → candidates → mcp_work_orders`; a local fictional record `WO-DEMO-001` for `P-101` and candidate passages labelled `pump.txt` are shown separately. The record's observation is in English even when Chinese is selected. The page says candidate evidence is unreviewed. / 工作流步骤包含上述四项；页面分别显示本地虚构工单 `WO-DEMO-001` 和 `pump.txt` 候选段落。即使选择中文，模拟工单内容仍为英文；界面提示证据未经人工审核。

**Meaning / 含义：** LangGraph coordinates steps; MCP retrieves the separate mock record. Neither the matching ID nor the record proves a cause or a repair. / LangGraph 协调步骤，MCP 读取独立模拟记录；编号匹配或出现工单不代表原因已确定。

## 2. Conflicting equipment IDs / 设备编号不一致

**中文步骤**

1. 保留或重新选择 **关键词**，勾选 **使用 LangGraph 工作流** 和 **在工作流中查询模拟 MCP 工单**。
2. 工作流设备编号输入 `P-101`；问题输入 `M-202 电机温度`；点击 **搜索**。

**English steps**

1. Select **Keyword** and check **Use LangGraph workflow** plus **Include synthetic MCP work orders in the workflow**.
2. Enter `P-101` as the workflow equipment ID, enter `M-202 motor temperature` as the question, and click **Search**.

**Expected / 预期：** a conflict warning says the mock lookup and remote summary are paused; no mock record appears in the workflow result, while `motor.txt` remains visible as unreviewed candidate evidence. The workflow step list can still contain `mcp_work_orders`: that is the step where the conflict was checked, not proof a tool call occurred. / 界面提示编号冲突、暂停模拟工单查询及远程摘要；工作流结果中没有工单记录，但仍展示未经审核的 `motor.txt` 候选资料。步骤列表中仍可能出现 `mcp_work_orders`，它表示执行了该步骤中的冲突检查，并不证明调用了工具。

**Meaning / 含义：** this guard compares certain explicit ID formats; it does not resolve every ambiguous device name. / 这是针对特定格式的明确编号检查，不能识别所有设备名称歧义。

## 3. Maintenance interval absent / 资料中没有维修周期

**中文步骤**

1. 选择 **关键词** 并勾选 **使用 LangGraph 工作流**；不要勾选 **在工作流中查询模拟 MCP 工单**。
2. 输入 `P-101 泵的维修周期是多久？`，点击 **搜索**。

**English steps**

1. Choose **Keyword** and check **Use LangGraph workflow**; leave **Include synthetic MCP work orders in the workflow** unchecked.
2. Enter `What is the pump maintenance interval?` and click **Search**.

**Expected / 预期：** candidate passages from `pump.txt` may still appear, but the page warns that they contain no explicit maintenance-interval clue and that remote summary is paused. There is no maintenance interval to report. / 虽然会显示 `pump.txt` 候选段落，但界面提示其中没有明确的维修周期线索、远程摘要已暂停；示例资料没有可报告的维修周期。

The Chinese question includes `P-101` intentionally: without it, `泵的维修周期是多久？` currently returns no passages in keyword mode, because a single Chinese character is not indexed by its two-character matching rule. Either outcome is not proof of answerability. / 中文问题刻意包含 `P-101`：目前只输入“泵的维修周期是多久？”时，关键词模式不会检索到段落，因为中文检索采用双字匹配，不索引单字。无论是否返回段落，都不能仅凭检索结果判断有无答案。

## What this does and does not prove / 这些示例说明什么

The demonstrations show specific UI paths using local simulated data, not industrial accuracy or an expert safety assessment. Candidate evidence and mock work orders are unverified; the interval and equipment warnings use narrow patterns and can miss or overflag cases. No LLM answer is tested, and the filename checker cannot establish whether generated claims are true. Do not use this prototype to perform actual maintenance. / 演示只验证模拟数据上的特定界面路径，不能证明工业准确率或安全性。候选证据和模拟工单未经审核；维修周期和编号提示只覆盖有限模式，可能漏报或误报。这里没有测试模型回答，文件名检查也不能证明生成内容属实。不得用此原型指导实际维修。
