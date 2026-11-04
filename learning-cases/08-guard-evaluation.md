# Case 08: A hint is not evidence sufficiency / 案例 08：提示不等于证据充分

## Question / 问题

A user asks `泵轴承应该每多久更换一次？` (`ch-zh-08`). No synthetic document provides a replacement interval. Keyword and embedding searches both return at least one pump passage.

用户询问“泵轴承应该每多久更换一次？”（`ch-zh-08`）。模拟文档没有提供更换周期，但关键词与向量检索都返回了泵相关段落。

## Observation / 实测

On 2026-11-04, the current simple interval pattern did not recognize this wording: the hint was `unverified`, and the optional generation guard did not block. This was a deterministic hint test, not an LLM response: **no model was called**. In contrast, an explicit wrong equipment ID triggered `equipment_mismatch` and the guard blocked optional remote generation. Both outcomes remain subject to human review.

2026-11-04 实测时，当前简单周期规则没有识别这一说法：提示为 `unverified`（未验证），可选远程摘要没有被该规则拦住。这只是确定性提示测试，**没有调用模型，也没有生成答案**。相比之下，明确输入错误设备编号时触发 `equipment_mismatch`，可选远程摘要被暂停。两种情况都需要人工审核。

The corresponding English keyword paraphrase case `ch-en-06` returned **no document**, which means the app would skip generation because there are no passages. That must be counted separately from a blocking hint; the guard was not exercised in that branch.

对应英文关键词换词题 `ch-en-06` 没有返回文档，应用因此不会进入生成。这个结果应与规则触发拦截分开统计，因为无资料时没有执行文档提示规则。

## Lesson / 学习要点

A guard is a narrow engineering check, not a guarantee of understanding. A missing hint does not prove evidence is sufficient; a blocking hint does not prove no answer exists. Rules can be expanded and checked for both missed cases and over-blocking, using independently reviewed cases before any industrial use.

规则是有限范围的工程检查，不能保证系统理解问题。未触发提示不证明证据充分；触发拦截也不证明没有答案。后续应同时检查漏拦截和过度拦截，在工业使用前由独立人员和专业人员审核测试案例。

Reproduce with `python -B evaluation/guard_challenge.py --embeddings`; see `evaluation/GUARD_CHALLENGE.md` for per-language metrics and limitations. / 在完整环境中运行该命令；分类统计和限制见对应评估说明。
