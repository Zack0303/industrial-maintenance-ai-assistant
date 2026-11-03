# Case 04: MCP as a tool interface / 案例 04：MCP 作为工具接口

## Question / 业务问题

A technician wants fictional work-order observations for equipment `P-101`. Previously our document search looked only at local paragraphs. The mock work-order service provides a separate, explicitly synthetic source. It cannot approve or perform a repair.

维修人员希望查看设备 `P-101` 的虚构工单观察记录。原有文档搜索只查本地段落；这个模拟工单服务提供另一个明确标注为模拟的数据来源。它不能批准或执行维修。

## Comparison / 技术对比

| | Direct Python call / 直接调用 | MCP stdio client / MCP 客户端 |
| --- | --- | --- |
| Interface / 接口 | Code imports a known function / 程序直接调用已知函数 | Client discovers and calls a named tool over a protocol / 客户端通过协议发现和调用工具 |
| Boundary / 边界 | Same Python process / 同一 Python 进程 | Separate local subprocess / 独立本地子进程 |
| Tradeoff / 取舍 | Less setup / 设置更少 | Standard interface and clearer separation, but SDK and process overhead / 标准接口、边界更清楚，但增加依赖和进程开销 |

The mock MCP server is deliberately small. MCP is neither a database nor an LLM, and a protocol alone does not enforce trustworthy data, permissions or safe actions.

模拟服务刻意保持简单。MCP 不是数据库或大模型；协议本身也不能保证数据可信、权限安全或操作安全。

## Verified behavior / 实测行为

With the official MCP SDK 1.30.0 and Python 3.12, a real stdio client discovered the tool and returned one fictional record for `P-101`; `P-999` returned an empty list with status `ok`; malformed `../test` returned `invalid_input`; a missing server produced a client error. These are protocol and behavior checks, not validation against a real CMMS or industrial data.

使用官方 MCP SDK 1.30.0 和 Python 3.12，真实 stdio 客户端发现工具并为 `P-101` 返回一条模拟记录；`P-999` 返回 `ok` 和空列表；无效输入 `../test` 返回 `invalid_input`；服务不存在时客户端报错。这些只是协议和行为检查，并非真实工单系统或工业数据验证。

Run instructions: `mock_mcp/README.md`. / 运行方法见 `mock_mcp/README.md`。
