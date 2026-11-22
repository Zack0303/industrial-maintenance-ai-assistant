# M1：模拟泵组需求与数据契约

> 本页保留 M1 阶段的历史状态；“尚未实现”等文字描述当时的阶段，不代表当前项目现状。当前实现见 [README](../README.md) 与 [MVP 产品需求](industrial-mvp-prd-zh.md)。

状态：离线合成数据、固定种子生成器和契约检查已交付；本阶段没有实现在线接入、自动诊断或报告生成。博世公开 JD 能力对照：业务需求与验收、设备台账及测点建模、数据治理与来源追溯、制造 Agent 的证据报告设计。个人作品，不代表博世内部方案；BCI 全称和实际技术栈待确认。

## 简短需求说明

维护工程师需要在某台泵的指定时间窗口内区分设备状态异常与数据问题，汇总可核查的证据并决定下一步人工检查。输入：设备 ID、UTC 半开时间窗口、症状或事件、设备测点数据、适用手册及可用维修记录。输出：有来源的观察、未确认原因假设、支持/反对证据、缺口、检查建议和人工复核状态。缺数据或型号不匹配时指出受影响判断并请求补充，不能把无记录当正常或将质量问题直接判为设备故障；两类问题可同时存在。当前维修记录仍为既有独立模拟 MCP 工单，尚未与本契约关联。

验收：三台设备的四类测点和手册可映射；固定种子重现六类场景；原始及标准化记录可通过稳定事件 ID 回溯，值、设备、时间和单位有一致性检查；报告样例引用存在、落在设备和窗口内，手册型号版本相符；正常、持续异常、跳变、冻结、掉线、证据不足有明确预期；复核状态为 pending，不能当作已确认的根因。检查只验证合成契约和样例，不验证工业诊断正确率。

## 数据字典与采样

机器可读台账见 [registry.json](../fixtures/industrial/registry.json)，三台泵分别为 P-101、P-102（SYN-P100）和 P-103（SYN-P200），别名唯一，四种测点分别是驱动端轴承温度 degC、泵轴承振动 RMS mm/s、电机电流 A、运行状态 0/1（无量纲）。每秒每测点一条；窗口 [开始, 结束)，时间均 UTC。振动为模拟汇总值，非高频波形。手册为 [manuals.json](../fixtures/industrial/manuals.json) 虚构型号版本及章节，不是制造商指导。

[scenarios.json](../fixtures/industrial/scenarios.json) 是预设标签及预期，所有场景目标 P-101，其他两台是同窗口背景；每个独立场景重用同一时间窗口，必须连同 scenario_id 查询。示例规则 example-1.0 以运行状态为 1 时温度 >80 degC 连续 6 秒作为异常候选；此阈值仅服务合成测试。跳变是人为注入的孤立值；冻结示例为运行期间连续 8 次相同读数的质量候选，并非通用冻结算法；掉线仅表示预设缺失。场景标签和质量标记由生成器预设，不是检测器输出。短窗口为可复现契约示例，不代表现场采样或工程阈值。

## 契约 v1.0.0

- 原始记录：`event_id` 在同一 scenario 内唯一且重放稳定；`scenario_id`、`synthetic`、`schema_version`、`source`、`source_point`、`source_timestamp`、`received_at`、原始 `payload.value/unit` 必填。这里来源为 fixture-generator 和模拟路径，不是 MQTT 或 OPC UA。事件身份以 `(scenario_id,event_id)` 为键；重复投递应保留原始投递并在下游按此键去重，冲突载荷需隔离，尚未实现。
- 标准化记录：保留上述来源字段和 event_id，增加 `equipment_id`、`metric`、`value`、规范 `unit`、`quality_flags` 数组和 `transform_version`。样例转换为 identity-1.0；源与标准化值相同。未来的单位转换须记录原值、转换规则及版本，不能覆盖原始记录。
- `quality_flags` 空数组代表未标记，**不证明数据可信**；样例使用 `suspect_jump` 和 `suspect_frozen`。未来可用 `duplicate`、`out_of_order`、`stale`、`bad_source_quality`；结构非法、未知设备/测点或不可解释单位应隔离并记录原因，尚未实现。事件时间用于窗口查询，接收时间用于延迟判断；无数据属于窗口级缺口，不能给不存在的记录加标记。冻结和跳变标记不自动排除真实设备异常。
- 设备、测点、单位、时间和来源映射来自台账及事件；未来 MQTT 主题或 OPC UA 节点须映射到该统一模型。事件 ID 的来源命名和跨重启持久化在协议实现时确定；样例不模拟真实投递、延迟或乱序。

## 报告契约与证据

[report-example.json](../fixtures/industrial/report-example.json) 是手写合成示例，不是应用生成结果。必填调查 ID、场景、设备、半开窗口、观察和记录 ID、假设及支持/反对证据、适用手册 ID/版本/章节、缺口、建议、生成方式及复核状态。观察是可核对事实；假设保持 unverified，支持和反对引用可为空但需说明缺口；推荐仅供人工判断。复核状态约定 pending / accepted / modified / returned，后续操作须记录人员、时间、版本及修改；目前只有 pending 样例，没有审批功能。自动引用检查仅验证存在及设备/时间/型号一致，不证明证据语义支持或安全。

## 复现与下一阶段

```
python3 -B simulator/industrial_m1.py --seed 42 --output /tmp/industrial-seed42.json
python3 -B -m unittest discover -s tests/industrial -v
python3 -B scripts/verify.py
```

生成文件 [generated-seed42.json](../fixtures/industrial/generated-seed42.json) 是可审查快照；不要将其视为真实采集。M2 从 MQTT QoS 1、重放去重、TimescaleDB 原始/标准化存储和质量规则开始，需补协议版本、冲突隔离、重连及数据库集成验证。后续 OPC UA、Agent、报告生成和确认均未实现。
