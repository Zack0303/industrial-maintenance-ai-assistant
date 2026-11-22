# M2：模拟数据接入（开发中）

JD 对照：设备数采、协议适配、时序存储、数据治理与查询服务。所有设备、阈值和数据为合成；本地匿名 broker 和固定测试密码仅用于隔离的个人演示，不能用于生产。已在本机运行 MQTT broker 与 TimescaleDB，并在受控合成环境验证传输、重放去重、消费者离线后队列重放和无缓存发布端离线数据缺失；这些测试不保证真实设备、所有断电或生产场景下不丢数。

## 数据流和契约

M1 生成器 → MQTT QoS 1 发布 → 消费端 → 原始投递、标准化记录及隔离原因 → 查询与质量摘要。消息仅包含合成数据；`scenario_id`、`event_id` 为身份。原始投递逐条留存；相同身份和载荷的重发只产生一次标准化记录；相同身份不同载荷隔离。事务成功后才发 QoS 确认，数据库故障时断开且不确认。已验证正常传输、重放及指定消费者断线重连场景，不保证所有断电、崩溃或离线时段的数据不丢失。发布端无持久队列；断线期间未发布的数据不会自动恢复。持久会话和 broker 持久化也不能保证未保存的设备样本被恢复。

校验设备、测点、单位、数值、时区和合成标记；来源 topic 与设备测点不一致时隔离。超过 30 秒的事件标记 stale，源时间比接收时间超前 5 秒标记 future_timestamp；同场景设备测点较已入库最大事件时间更早则标记 out_of_order。这些为演示规则，不代表工业阈值；固定历史样例按当前时间重放会被标为 stale。质量标记不等于设备故障，数值超限也不因此自动删除。合成数据以一秒为预期采样间隔，查询窗口必须对齐整秒，窗口统计缺失秒数；查询结果被截断时不计算缺失。

## 本地运行

需要 Docker Compose、网络获取固定镜像及 Python 依赖；准备完依赖后不需要 API 密钥或远程模型。本地端口只绑定 127.0.0.1。数据库初始化脚本只在新数据卷首次创建时执行；避免对已有数据卷直接重置。

```bash
# 先启动 Docker Desktop，并进入本项目目录
export PATH="/Applications/Docker.app/Contents/Resources/bin:$PATH"  # macOS Docker Desktop
source .venv-full/bin/activate
python -m pip install -r requirements-industrial.txt  # 已安装时无需重复
docker compose -f infra/compose.yaml up -d
python -m industrial_mvp.mqtt consume
# 另开终端
python -m industrial_mvp.mqtt publish --scenario sustained
python -m industrial_mvp.query --scenario sustained --equipment P-101 --metric bearing_temp --start 2026-01-01T00:00:00Z --end 2026-01-01T00:00:12Z
```

发布后消费者异步入库，立即查询可能暂时显示缺失；等待消费完成后再查。演示结束运行 `docker compose -f infra/compose.yaml stop` 停止容器并保留数据；退出 Docker Desktop 可停止引擎。

用于专门合成测试库的集成检查：`INDUSTRIAL_TEST_DSN="$INDUSTRIAL_DSN" python -B -m unittest discover -s tests/industrial -v`。该测试写入唯一场景，不删除其他数据。现有 `python -B scripts/verify.py` 在未配置测试库时明确跳过数据库集成测试。2026-11-14 历史结果：模拟 sustained 场景的 144 条记录经 MQTT 入库，重放后仍为 144 条；P-101 温度 12 条、缺失 0，历史时间全部标记 stale。60 项测试、0 跳过、0 失败。此后指定的消费者断线排队、无缓存发布端丢失及更多合成场景已执行；最新完整回归和范围见 [验收记录](../evaluation/industrial/results/2026-11-21-final-acceptance.md)。


## OPC UA synthetic snapshots (M3 in progress)

Install asyncua 1.1.5 from requirements-industrial.txt. Start the local database, then run `python -m industrial_mvp.opcua serve --scenario normal --tick 0` in one terminal and `python -m industrial_mvp.opcua read` in another. The local-only endpoint exposes one JSON variable per synthetic point under each device, with source timestamp and status. It is a snapshot, not a real device address space or continuous collection. The adapter retains source status with the raw delivery and flags non-good status as `bad_source_quality`. Missing nodes are counted, not invented. The unsecured endpoint is only for local simulation.

Run integration tests with `INDUSTRIAL_TEST_MQTT=1 INDUSTRIAL_TEST_OPCUA=1 INDUSTRIAL_TEST_DSN="$INDUSTRIAL_DSN" python -B scripts/verify.py`. Tests use the broker's fixed consumer ID; do not run another consumer concurrently. On 2026-11-15 this ran 63 tests with no skips or failures, including MQTT queued delivery after consumer reconnect, OPC UA missing nodes, uncertain quality and replay. At that date device-side uncached loss, OPC UA subscriptions and reconnect, and cross-protocol equivalence remained unverified. Later controlled tests covered uncached loss, subscription reconnect and one sustained cross-protocol scenario; they do not establish complete protocol equivalence.


## Continuous synthetic OPC UA subscription (M3)

With the local database running, start `python -m industrial_mvp.opcua_stream subscribe` in one terminal, then `python -m industrial_mvp.opcua_stream serve --scenario sustained --scenario-id ua-demo-sustained` in another. The server emits one synthetic tick per second by default and retains its latest values after replay. The subscriber records source timestamps, OPC UA status and normalized deliveries, and emits connection/delivery/error status events. Choose a different scenario ID from MQTT runs: identity is `(scenario_id,event_id)` and protocol payloads are not byte-identical; this demo does not perform cross-source identity reconciliation.

A local integration test stopped and restarted the OPC UA server. The subscriber reconnected, captured the latest available value and later samples, and left uncached ticks 02 and 03 missing. It also verified an uncertain source status is flagged `bad_source_quality`. Another test passed one sustained P-101 scenario through actual MQTT and OPC UA streams using distinct scenario IDs; temperature and running-state times, values and units, and report candidate matched. This is not a guarantee of OPC UA historian recovery, no-loss delivery, production security or equivalence for every scenario. Unsecured simulation listens only on loopback; do not use it with real systems.

Full integration verification on 2026-11-15: 85 tests, no skips or failures. The subscriber uses local database writes in the notification handler; failures trigger reconnect but intermediate uncached changes may be lost.

A subsequent local MQTT test disconnected the synthetic publisher without a persistent buffer and intentionally did not publish ticks 02 and 03. After reconnect, the database retained only ticks 00, 01, 04 and 05, and the report marked two missing seconds. This verifies the simulated no-buffer behavior; it does not predict a real device or broker failure.

运行以上数据库集成命令前，在项目目录执行 `. scripts/industrial-env.sh`，以加载本机合成环境配置；数据库需已启动。
