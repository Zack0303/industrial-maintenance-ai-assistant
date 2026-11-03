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
