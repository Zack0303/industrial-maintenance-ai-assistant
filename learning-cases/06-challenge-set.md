# Case 06: retrieval and unsupported questions / 案例 06：检索与无法回答的问题

## Scenario / 场景

The synthetic corpus describes pump `P-101`; a question asks for the vibration history of `P-999` (`ch-en-10` or `ch-zh-10`). It also asks about a maintenance interval and motor bolt torque, none of which appears in the sample data. The labels expect no answer-supporting passage.

模拟资料描述的是泵 `P-101`，问题却询问 `P-999` 的振动历史（`ch-en-10`、`ch-zh-10`）。另有维修周期、电机螺栓扭矩等问题，模拟资料均没有提供答案。标注结果是不应存在能够支持回答的段落。

## Observed / 实测结果

On 2026-11-03 both keyword and local embedding retrieval returned passages for all six unsupported questions in each language. For `P-999`, passages about `P-101` appeared. A result can be topically related while referring to a different device; neither a keyword match nor vector similarity verifies the equipment ID or supports the requested answer. Separately, embeddings found the expected paragraph for English paraphrase `ch-en-06` where keyword retrieval returned none; this is one example, not proof of overall superiority.

2026-11-03 实测时，关键词和本地向量检索对每种语言的六道无答案问题都返回了段落。询问 `P-999` 时出现的是 `P-101` 的资料。主题相关不等于设备相同；关键词匹配和向量相似度都不会核实设备编号或证明资料能回答问题。另外，英文换词题 `ch-en-06` 中，向量检索找到了预期段落而关键词没有结果；这是一个案例，不能证明整体效果更好。

## Interpretation / 解读

This is a retrieval check, not a generated-answer or refusal evaluation. It is reasonable for a search engine to return related candidates as long as it labels them as unverified. The product must not present those candidates as a verified answer; assessing sufficiency and source/device consistency is a separate step requiring its own evaluation.

这是一项检索检查，不是生成回答或拒答能力评估。搜索工具返回相关候选资料本身可以是合理的，但必须明确标记未审核；产品不能把候选资料当成已经验证的答案。证据是否足够、来源和设备是否一致，需要独立判断和评估。

Run `python -B evaluation/challenge.py --embeddings` in the full environment. The question set and labels are manually authored and not independently reviewed; this is not an industrial safety test. / 在完整环境中运行上述命令。题目及标注由项目开发者编写，未经独立专家审核，不能作为工业安全测试。
