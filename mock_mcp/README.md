# Local mock MCP work orders / 本地 MCP 模拟工单

This is a separate local learning example, **available in Streamlit separately or as an optional LangGraph step**. It uses the official MCP Python SDK v1.30.0 and a stdio subprocess. There is exactly one read-only lookup tool and two hand-authored fictional observations held in memory. It never accesses an actual work-order database, opens an MCP network listener, or provides repair instructions. Human judgment is still required. Read-only means this implementation exposes no write tool; it is not an operating-system isolation guarantee.

这是一个独立的本地学习示例，**已支持 Streamlit 独立查询，也可作为 LangGraph 的可选步骤**。使用官方 MCP Python SDK v1.30.0，通过标准输入输出连接子进程。服务只提供一个只读查询工具，数据是内存中的两条虚构观察记录；不会访问真实工单系统、监听网络或提供维修操作指令。仍需人工判断。“只读”表示本实现没有提供写入工具，并不意味着操作系统级隔离。

## Run / 运行

MCP SDK 1.30.0 requires Python 3.10 or newer. The main app may have a Python 3.9 environment; create a separate environment if necessary. No API key or model is required. Installing the SDK requires network access once.

SDK 1.30.0 需要 Python 3.10 或更新版本。主应用可能使用 Python 3.9，因此必要时单独建立环境。运行不需要密钥或模型；首次安装 SDK 需要联网。

```bash
python3.12 -m venv .venv-mcp
source .venv-mcp/bin/activate
python -m pip install -r requirements-mcp.txt
python -B mock_mcp/client.py P-101
python -B -m unittest discover -s tests -p test_mock_mcp.py -v
```

The client launches the server using the same Python interpreter, negotiates the protocol, discovers `search_mock_work_orders`, calls it, and prints the response. `P-101` returns one synthetic record; `P-999` is a successful empty lookup; invalid inputs such as `../test` yield `invalid_input`. If startup, protocol, or tool execution fails, the client raises an error rather than pretending that no record exists. Input accepts uppercase 1–3 letters, a hyphen, then three digits. Output is capped at five records. The result is untrusted data, not instructions to an agent.

客户端使用同一个 Python 启动服务，协商协议、发现 `search_mock_work_orders`，调用工具并打印结果。`P-101` 返回一条模拟记录；`P-999` 是成功但无记录；`../test` 等无效输入返回 `invalid_input`。启动、协议或工具失败会报告错误，不会伪装成无记录。只接受 1–3 个大写字母、连字符、三位数字，最多返回 5 条记录。返回内容是待核对的数据，而非给 AI 的指令。

Reference: [official MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk/tree/v1.30.0). Stdio transport uses a local process and is not a remote production integration.
