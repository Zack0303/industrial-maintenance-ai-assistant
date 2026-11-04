# Case 10: One question, several technologies / 案例 10：一个问题，多种技术

Follow [the three bilingual demo scenarios](../docs/DEMO.md) for exact UI steps. They run on fictional local data with the remote LLM unchecked. / 实际操作步骤见[中英文演示](../docs/DEMO.md)。演示使用本地虚构数据，远程大模型保持关闭。

| Question / 学习问题 | Technology / 技术 | What it does here / 在本项目中做什么 | What it does not establish / 不能证明什么 |
| --- | --- | --- | --- |
| How is the question entered? / 怎么输入？ | Streamlit | Provides the bilingual local UI. / 提供本地双语界面。 | The UI does not validate engineering decisions. / 界面不验证维修决定。 |
| Which passages use similar words? / 哪些段落词语相近？ | Keyword retrieval / 关键词检索 | Matches English words or Chinese two-character sequences. / 匹配英文词和中文双字片段。 | Same words need not answer the question; synonyms may be missed. / 词语相同不代表有答案，也可能漏掉同义词。 |
| Could a paraphrase find a passage? / 换一种说法呢？ | Local embeddings / 本地向量 | An optional installed local model ranks semantic similarity. See [embedding setup and comparison](../EMBEDDINGS.md). / 可选本地模型按语义相似度排序，参见安装和比较记录。 | Nearest passages can still be wrong or unanswerable. / 最相近的段落仍可能错误或没有答案。 |
| Which step happens next? / 先后步骤怎么组织？ | LangGraph | Runs validation, retrieval and candidate/no-evidence routing; optionally coordinates a mock tool step. / 组织检查、检索和分支，可选执行模拟工具步骤。 | A graph step in the trace is not evidence that an external tool was called; the ID conflict check can stop it. / 步骤出现在记录里不代表一定调用了工具；编号冲突会阻止调用。 |
| Where does a work-order record come from? / 工单从哪里来？ | MCP | A local client discovers and calls a separate mock tool for fictional records. / 本地客户端发现并调用独立模拟工具，读取虚构记录。 | It is not a real work-order connection and does not by itself ensure truth or safety. / 它没有连接真实工单系统，也不自动保证真实性或安全。 |
| Is the evidence sufficient? / 证据足够吗？ | Narrow hints + human review / 有限提示与人工审核 | Flags certain interval-clue or explicit equipment-ID issues and displays unreviewed sources. / 提示部分维修周期线索或明确编号冲突，展示未经审核的来源。 | Hints cannot generally determine answerability, safety or all equipment identities. / 提示无法普遍判断有无答案、安全性或所有设备身份。 |
| Can it write a summary? / 能生成摘要吗？ | Optional remote LLM / 可选远程模型 | Can be explicitly enabled after authorization and key setup. / 获得授权并配置密钥后可明确启用。 | The demo does not call it; filename checking does not validate claims. / 演示不调用模型；文件名检查不能验证摘要内容。 |

**Three comparisons / 三个对照：** matching `P-101` shows separate document and mock work-order evidence; `M-202` question plus `P-101` input shows an explicit conflict blocking the mock lookup; the interval example shows that returned text can lack the requested answer. All remain fictional and require qualified human review. / `P-101` 匹配场景展示文档与模拟工单是不同来源；`M-202` 问题配 `P-101` 输入展示编号冲突会阻止模拟查询；维修周期场景展示检索到的文字仍可能没有答案。所有例子都是虚构的，须由合格人员审核。
