# Case 01: wording and meaning / 案例 01：用词与语义

## Business question / 业务问题

A technician asks `Why is the electric drive overheating?` (`en-05`). The labelled synthetic evidence is the paragraph in `data/motor.txt` containing “elevated motor temperature” and mentioning restricted ventilation as a fictional investigation topic.

维修人员询问：“电驱动装置为什么过热？”对应英文测试 `en-05`。人工标注的证据是 `data/motor.txt` 中描述电机温度升高的模拟段落，其中把通风受限列为一个虚构调查方向。

## Observed keyword result / 关键词检索实测

On 2026-11-03, English keyword retrieval returned **no passage**. The query's useful tokens do not overlap with the labelled paragraph's relevant wording. This is a missed retrieval, not proof that the document contains a verified cause or solution.

2026-11-03 的英文关键词检索返回 **0 个段落**。问题中有效词语没有与目标段落的相关表述匹配。这是一次检索遗漏，不表示文档证明了真实原因或维修方法。

The separately evaluated Chinese question `驱动装置过热的可能原因？` (`zh-05`) did return the labelled motor passage first, **but also returned the pump passage**, both with score 1. Both synthetic passages contain “可能”, so this hit alone does not demonstrate that the retriever understood “驱动装置” or “过热”.

单独评估的中文问题 `驱动装置过热的可能原因？`（`zh-05`）将目标电机段落排在第一，同时也返回了泵段落，两者匹配分数都是 1。两个模拟段落都包含“可能”，因此这次命中不能证明系统理解了“驱动装置”或“过热”。

## Next comparison / 下一步对比

**Embeddings comparison:** An embedding model represents text as numerical vectors; a similarity search may find related wording even without exact shared keywords. It may also rank the wrong evidence highly. Run the same case against a specified model and record the retrieved paragraph and score before drawing conclusions. The example does not evaluate the truth of any generated answer.

**Embeddings 对比：** 向量模型将文本表示为数字向量，相似度搜索可能找到措辞不同但语义相关的内容，也可能将错误证据排在前面。应使用明确的模型运行同一道题，记录实际段落与分数，再作判断。本案例不评估生成答案的真实性。

## Measured embedding comparison / 向量实测对比

On 2026-11-03 the pinned local multilingual MiniLM model ranked `data/motor.txt` first for `en-05` (cosine similarity approximately 0.284); keyword returned none. This single example illustrates a semantic match, not general reliability. See `EMBEDDINGS.md` for the full model revision and results.

2026-11-03 使用固定版本的本地多语言 MiniLM 模型，`en-05` 的第一条结果为 `data/motor.txt`（余弦相似度约 0.284）；关键词检索没有结果。这是单个语义匹配例子，不能证明总体可靠性。完整模型版本及结果见 `EMBEDDINGS.md`。
