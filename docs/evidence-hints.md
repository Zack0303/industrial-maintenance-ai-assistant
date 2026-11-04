# Evidence hints / 证据提示

The app displays retrieved documents as candidates requiring qualified review. A deterministic guard identifies a narrow set of English and Chinese maintenance-cadence questions (for example `pump maintenance interval` and `维修周期`). If retrieved document passages contain no explicit cadence clue, it warns that the passages may not answer the question and prevents the optional remote summary; it still displays candidates and any independently obtained synthetic MCP work orders. Missing results and retrieval errors retain their existing separate treatment. The guard does not examine MCP records, the full document collection, images or external systems.

应用将检索到的文档展示为尚需合格人员审核的候选资料。一个简单规则识别部分中英文维修周期问题（例如 `pump maintenance interval`、`维修周期`）；如果候选文档没有明确的周期线索，就提示可能无法回答并暂停可选远程摘要，同时保留原文和已取得的模拟工单。规则不检查 MCP 工单、完整文档库、图片或外部系统。

## Limits / 局限

- This is a small, inspectable rule, **not an answerability classifier or a sufficiency, truth, confidence, approval or safety determination**. Every other situation is labelled `unverified`, including when a clue appears.
- A clue can be negated, unrelated to the equipment, or even document a wrong value; its presence is not evidence the question can be answered. A valid answer using different wording can be missed. Other missing facts such as lubricant capacity are not checked.
- The rule can produce false warnings and can miss unsupported answers. LLM output remains unvalidated when generation is allowed; human review remains required. No confidence threshold is inferred from keyword or cosine scores.
- This runs only on retrieved passages. A document elsewhere may contain the needed evidence even when this check reports no clue. MCP source status is not folded into the assessment; an unavailable tool is not treated as an empty result.

这是一个可检查的小规则，**不是判断证据充分、真实性、置信度、批准或安全性的分类器**。有线索也只标为未验证；线索可能是否定句、与设备无关或是错误信息，其他表达也可能被漏掉。它不检查润滑油容量等其他事实，可能误报或漏报。允许生成的模型摘要仍未经过验证，必须人工核对。它只检查检索到的文档，不检查完整资料库或 MCP 工单，因此不能说明其他来源中是否存在答案。

Run `.venv-full/bin/python -B -m unittest discover -s tests -p 'test_evidence*.py' -v` to exercise the bilingual rule, a known blind spot and the UI's no-network blocking behavior. These tests are functional checks, not an industrial validation or a measurement of general answerability.

## Explicit equipment ID mismatch / 明确设备编号不一致

When the question contains an explicit ID in the form `P-101` and a retrieved document mentions any ID not in the question, the app warns and pauses optional remote generation, while retaining documents and MCP results. This includes mixed sets with a matching and a conflicting candidate. Comparison is case-insensitive and checks only explicit IDs in the **question and retrieved document text**; an additional graph guard compares the question against the explicit MCP equipment input before any tool call; it does not independently inspect returned MCP records. IDs missing from the question or documents, alternative spellings and equipment mentioned without this exact format are not resolved. Matching IDs do not establish relevance, completeness, truth or safety, and conflicting IDs may occur in a legitimate comparison. All evidence remains unverified.

当问题有 `P-101` 格式的明确编号，而检索到的文档提及问题中没有的其他编号时，应用提示并暂停可选远程摘要，同时保留原文和模拟工单；即使同时有匹配与不匹配的候选文档也会提示。该检查不区分大小写，只比较**问题和检索到的文档文本**里的明确编号，图流程另在调用工具前检查 MCP 输入框，但不会独立检查返回的工单；缺少编号、不同编号格式或没有这个格式的设备名称都不能识别。编号匹配并不证明资料相关、完整、正确或安全；比较设备的问题也可能触发提醒。所有资料仍未验证。


## Workflow equipment selection / 工作流设备选择

The MCP equipment field starts blank. An empty field blocks the mock lookup and optional remote summary, while preserving retrieved documents. If the question explicitly names a supported-format identifier and it conflicts with the entered ID, the graph itself blocks the mock lookup; the UI warns and pauses optional remote generation. This is a narrow, case-insensitive string comparison, not entity resolution or proof of matching equipment. Question wording without a supported explicit identifier and unexpected or misleading tool records still need human review.

MCP 设备输入框默认为空。未输入编号时，不调用模拟工具，也暂停可选远程摘要，但保留文档。若问题有支持格式的明确设备编号且与输入编号冲突，图流程会阻止模拟查询；界面提示并暂停远程摘要。这只是有限的字符串比较，不是设备实体识别，也不能证明设备匹配。没有标准编号的问题和工具返回异常或误导记录仍须人工审核。
