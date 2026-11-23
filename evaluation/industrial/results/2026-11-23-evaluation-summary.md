# 2026-11-23 合成 MVP 与本地模型评估

- 从隔离合成 MQTT、OPC UA、TimescaleDB 环境运行 `scripts/verify.py`：132 项，0 跳过、0 失败、0 错误。新增评估代码的 2 项针对性离线测试单独通过，未包含于此 132 项。
- Ollama 0.34.0 运行于本机回环，qwen2.5:0.5b（模型 ID `a8b0c5157701`）对同次 MQTT→MCP/LangGraph 流程产生的 7 个自编合成报告执行真实调用。7/7 成功选择已有观察，7/7 未遗漏观察（每例仅 1–2 条）；引用从报告复制，保留全部质量候选、未确认假设和缺口，原报告未改变。固定场景与脚本化模拟复核 7/7 符合自编预期，独立于生成步骤的有限引用核对 7/7 通过。参见 `2026-11-23-end-to-end-local-model.json` 与 `2026-11-23-evidence-audit.json`。
- 实时模拟链路另以 Streamlit AppTest 实际点击持久告警打开调查、调用同一本地模型、以脚本扮演工程师接受并创建模拟任务；告警 12 个证据 ID 都属于本次报告的 30 个引用，手册匹配；模型前后任务数均为 0。参见 `2026-11-23-live-ui-model.json`。首次尝试模拟器提前停止，原因未确定；有诊断日志的重试以及添加断言后的再运行均通过，不能宣称无抖动。
- 限制：本地模型只选已有观察 ID，非自由文本解释或根因推理；每场景一次、少量观察、同一开发者生成输入和规则，无真实用户/独立专家评估。脚本化复核不是实际人工审核。未使用真实数据、真实设备或付费 API。

## 复现（已准备依赖、Ollama 服务与模型）

在项目目录启动专用的合成本机 MQTT 与数据库，确保没有其他演示消费者冲突。当前密码从本机生成文件读取，不记录到结果中。然后运行：

```bash
. scripts/industrial-env.sh
.venv-full/bin/python -B evaluation/industrial/local_model_evaluation.py --model qwen2.5:0.5b --output /tmp/industrial-evaluation.json
INDUSTRIAL_LOCAL_MODEL=qwen2.5:0.5b .venv-full/bin/python -B evaluation/industrial/live_ui_model_evaluation.py /tmp/industrial-live-ui.json
```

以上会向所配置的合成数据库写入测试数据和模拟任务，仅使用专用测试库；不会操作真实设备。模型准备需网络并占用本机空间，运行时不调用付费 API。临时模型可按需移除。
