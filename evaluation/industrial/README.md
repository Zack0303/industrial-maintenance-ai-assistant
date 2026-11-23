# Synthetic industrial data-flow regression

On 2026-11-15 the local evaluator published seed-42 synthetic P-101 scenarios through MQTT, waited for TimescaleDB persistence, and invoked the MCP/LangGraph investigation. Normal, sustained temperature, isolated jump, frozen value, missing/offline, and insufficient evidence each matched the checked expected category, hypothesis count and missing-sample count (6/6). The result file includes the input messages, expectations, actual results, traces and reports. Findings refer to report evidence IDs; this is a structural check, not semantic proof.

This set, its labels and the rules are developer-authored together; results do not estimate performance on real equipment or replace independent review. A missing interval indicates missing samples, not why data stopped. The frozen rule can flag a legitimately stable value; jump thresholds are fictional. The evaluation is not a full OPC UA, human-review, permission or safety test. No remote model or real equipment was used.

Reproduce after starting the local Compose broker and database, installing project dependencies, and ensuring no other consumer uses the fixed demo client ID:

```bash
python -B evaluation/industrial/run.py --output /tmp/industrial-evaluation.json
```

The run writes new, uniquely named synthetic scenarios to the local database and saves a JSON result; it does not delete existing data. The consumer is stopped when the script exits. Tests that exercise UI review and task completion are separate; see `docs/industrial-investigation.md`.

On 2026-11-19 the same six synthetic cases passed again after fictional work-order history was connected. The full inputs, expectations, actual reports and five-call tool traces are in [the saved result](results/2026-11-19-history-seed42.json). This is the same developer-authored scenario set, not independent validation.

On 2026-11-21 an offline audit rechecked the saved 2026-11-19 six-case results: 6/6 passed. The checker compares report records with the saved synthetic inputs, verifies device/scenario, metric, numeric value, unit and half-open window, referenced IDs, manual model and section, and independently checks the narrow six-consecutive-running-high-temperature support. It verifies that MQTT delivery IDs are present, but does not re-query original database deliveries or prove real-world causes. The quality-candidate rule semantics and other report prose still need separate review. Run:

```bash
python -B evaluation/industrial/check_evidence.py evaluation/industrial/results/2026-11-19-history-seed42.json --output /tmp/industrial-evidence-audit.json
```

Saved output: [offline evidence audit](results/2026-11-21-evidence-audit.json). The source scenarios and algorithm are self-authored; this is not independent expert validation.

2026-11-21 最新合成 MVP 完整回归为 116 项零跳过，六类场景及证据核对重跑通过；从空的隔离数据库运行实际启动脚本，界面健康接口返回 HTTP 200。范围和 AI 路径的限制见[本地验收记录](results/2026-11-21-final-acceptance.md)。

规则候选现可通过只读 MCP 服务查询，并与调查缓存数据进行一致性比较；2026-11-21 最新 122 项完整回归及六类场景结果见 [规则服务验证](results/2026-11-21-analysis-service.md)。

2026-11-21 新增并存场景：在持续高温合成数据前段注入孤立跳变。七类场景从 MQTT 到报告回归均通过；独立字段/引用核对 7/7 通过。并存场景在保留未确认的高温候选时将跳变记录排除在其支持证据之外。结果、预期和原始合成输入见 [七场景结果](results/2026-11-21-combined-scenarios.json) 和 [证据核对](results/2026-11-21-combined-audit.json)。这是开发者自编场景，不代表真实准确率。

七个场景的模拟复核决定、请求重放及模拟任务结果也已逐例保存；脚本预设决定，不是真实工程师审核。复现命令和记录见 [逐例模拟复核](results/2026-11-21-scenario-reviews.md)。

## 2026-11-23 同次本地模型链路

[评估说明](results/2026-11-23-evaluation-summary.md)与[完整结果](results/2026-11-23-end-to-end-local-model.json)记录七类自编合成场景；[有限证据核对](results/2026-11-23-evidence-audit.json)和[实时告警到界面及模型](results/2026-11-23-live-ui-model.json)分别保存。模型只选择已有观察；人工决定由脚本模拟，结果不代表真实设备准确率。复现脚本会写入合成数据库，必须使用专用测试库；不调用付费 API。


扩展模型选择和研究性自由文字的自编案例、结果与局限见 [2026-11-23 扩展评估](results/2026-11-23-local-model-challenge-summary.md)。自由文字只做独立研究，不作为用户界面、告警或任务依据。
