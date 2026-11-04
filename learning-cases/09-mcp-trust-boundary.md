# Case 09: MCP protocol and trust / 案例 09：MCP 协议与信任边界

A valid MCP tool call does not mean its returned text is trustworthy. For this local demonstration, the client validates the structure, requested equipment ID, synthetic marker, record count and the exact two known fictional fixtures. An unexpected record is an error, not a successful empty lookup. An automated test starts a separate fake MCP server returning an instruction in a record; the client rejects that response.

MCP 调用符合协议，不表示返回内容可信。这个本地演示的客户端检查格式、所查询设备编号、模拟标记、记录数量，以及是否与两条已知虚构记录完全一致。意外记录会报错，而不是当作“没有记录”。自动化测试启动一个假的 MCP 服务，在记录中返回指令，确认客户端拒绝该结果。

The exact fixture allowlist is deliberately restrictive and must be updated when the fictional fixtures change; it is not suitable as a real work-order integration design. It does not establish truth, stop a server from forging an allowed empty result, isolate a process, enforce a network boundary, or provide general prompt-injection protection. Real systems require their own authentication, authorization, provenance, resource controls, data governance and expert evaluation.

严格的固定记录列表仅用于当前演示，新增模拟记录时须同步更新；它不适用于真实工单接入，也不能证明真实性、阻止服务伪造空结果、隔离进程或提供通用提示注入防护。真实系统需要另行设计认证、权限、来源、资源限制、数据治理和专家评估。

Run the full offline checks with `python -B scripts/verify.py` in the full environment. / 在完整环境中运行该命令可验证。
