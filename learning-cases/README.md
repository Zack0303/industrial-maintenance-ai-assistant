# Learning cases / 学习案例

These cases explain concepts using reproducible observations from the project's **fictional** maintenance texts. They are educational examples, not equipment guidance. Evidence must be reviewed by a qualified person.

这些案例使用本项目的**虚构**维修资料和可复现结果解释技术，不是设备维修指南。实际证据须由合格人员审核。

| Case / 案例 | Concept / 概念 | Evaluation IDs |
| --- | --- | --- |
| [01 — Wording and meaning / 用词与语义](01-wording-and-meaning.md) | Keyword and embedding comparison / 关键词与向量检索对比 | `en-05`, `zh-05` |
| [02 — Relevant equipment, missing answer / 有设备信息，但没有答案](02-evidence-and-no-answer.md) | Retrieval is not answerability / 检索结果不等于答案 | `en-08`, `zh-08` |
| [03 — LangGraph workflow / 工作流](03-langgraph-workflow.md) | Direct Python vs. graph branching / 普通流程与图分支 | `pump vibration`, `compressor` |
| [04 — MCP mock tool / MCP 模拟工具](04-mcp-mock-tool.md) | Protocol and tool discovery / 协议与工具发现 | `P-101`, `P-999` |
| [05 — LangGraph + MCP](05-langgraph-mcp.md) | Combined workflow and source failures / 联合流程与来源故障 | `P-101`, `P-999` |
| [06 — Retrieval challenge / 检索挑战](06-challenge-set.md) | Unsupported questions and device IDs / 无答案问题与设备编号 | `ch-en-10`, `ch-zh-10` |
| [07 — Citations and grounding / 引用与依据](07-citations-and-grounding.md) | Known filename is not evidence / 文件名正确不等于证据充分 | offline fake response |
| [08 — Guard evaluation / 提示规则评估](08-guard-evaluation.md) | Missed cases and limits / 漏检与局限 | `ch-zh-08` |
| [09 — MCP trust boundary / MCP 信任边界](09-mcp-trust-boundary.md) | Protocol versus trusted data / 协议与可信数据 | fake stdio server |
| [10 — Technical map / 技术地图](10-technical-map.md) | One scenario, multiple technologies / 一个场景，多种技术 | bilingual demo |

Reproduce the keyword baseline from the project root with `python3 -B evaluation/run.py`. For individual questions, use the language selector in the app or run:

在项目根目录运行 `python3 -B evaluation/run.py` 可复现关键词基线。单独问题可以在应用中选择语言，或执行：

```bash
python3 -B -c "from pathlib import Path; from qa import retrieve; print(retrieve('Why is the electric drive overheating?', Path('data')))"
```

The bilingual test questions are separate examples against their respective language-specific documents, not cross-language retrieval. To compare approaches fairly, keep questions, documents and labels fixed, record method/model and actual results, then note limitations. These self-authored cases are small and lack independent expert review; do not infer overall system accuracy from them.

中英文问题分别检索对应语言的资料，并非跨语言搜索。公平比较时固定问题、资料和标签，记录实际方法、模型、结果及局限。案例数量少且由开发者自行编写，未经独立专家审核，不能据此推断系统的整体准确率。
