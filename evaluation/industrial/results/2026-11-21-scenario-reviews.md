# 七个合成场景的模拟复核记录（2026-11-21）

本次使用独立本地 MQTT 和 TimescaleDB，执行七个开发者自编场景，从数据投递经过 MCP / LangGraph 到报告，再由脚本调用模拟复核服务。**复核决定由脚本预设，不是真实工程师审核。**

- 正常、跳变、冻结、掉线、证据不足：模拟退回，不创建任务。
- 持续高温：模拟接受，创建并完成一条模拟任务。
- 跳变与持续高温并存：模拟修改并填写说明，创建并完成一条模拟任务。
- 每个请求均重复提交同一请求键，返回原结果而没有重复创建任务；脚本查询数据库保存实际复核状态、模拟复核人、说明、时间、任务状态与结果。

七个场景均符合以上预期；记录中每例包含合成输入、规则期望、实际发现、工具轨迹、初始报告，以及分开的模拟复核和模拟任务结果：[完整结果](2026-11-21-scenario-reviews.json)。随后按既有范围重新核对设备、窗口、数值、引用和虚构手册，7/7 通过：[证据核对](2026-11-21-scenario-reviews-audit.json)。

```bash
# 只在专用的本地合成数据库与 MQTT 服务启动后执行；会写入新的合成记录
.venv-full/bin/python -B evaluation/industrial/with_review.py --output /tmp/industrial-scenario-reviews.json
.venv-full/bin/python -B evaluation/industrial/check_evidence.py /tmp/industrial-scenario-reviews.json --output /tmp/industrial-scenario-reviews-audit.json
```

脚本不删除数据，使用独立场景和请求键；输出、数据库及任务均是合成演示。该验证不证明真实维修结论、安全性、权限、生产工单集成或独立专家/用户验收。模型、手册和规则的局限见 [项目进度](../../../PROGRESS.md)。
