# Case 02: retrieved evidence is not necessarily an answer / 案例 02：检索结果不一定包含答案

## Business question / 业务问题

`What is the pump maintenance interval?` (`en-08`). The synthetic pump documents contain no maintenance interval, so the evaluation label expects no matching evidence for this question.

`泵的维修周期是多久？`（`zh-08`）是对应的中文测试。中文模拟资料中同样没有维修周期，因此期望结果是不返回匹配证据。

## Observed keyword result / 关键词检索实测

On 2026-11-03, the English keyword search returned two `pump.txt` passages because they shared the token “pump” with the question. Neither passage contains a maintenance interval. For this case, the baseline records a **no-answer false positive** (a passage was returned despite no answer evidence).

2026-11-03 的英文关键词检索返回两个 `pump.txt` 段落，因为它们与问题都含有 `pump`。但两个段落都没有维修周期，因此这道题被记录为**无答案情形下的误返回**。

The Chinese keyword search returned **no passage** for `zh-08`. Its simple two-character matching behaves differently from English word matching. The different outcome on this single example is not evidence that one language is generally safer.

中文 `zh-08` 返回 **0 个段落**。当前中文使用简单的双字匹配，行为与英文按词匹配不同；一个案例的差异不能证明某种语言总体上更安全。

## Next comparison / 下一步对比

**Embeddings comparison:** A semantic retriever may still return passages that discuss pumps without stating a maintenance interval. Finding a related document and deciding whether it actually supports an answer are separate tasks. Compare the actual retrieved passages first; later evaluate evidence sufficiency, citations and whether a generated response properly admits uncertainty.

**Embeddings 对比：** 语义检索也可能找到谈论泵、却没有维修周期的段落。找到相关资料和判断资料是否真正支持回答是两项不同任务。先比较实际检索结果，再分别评估证据是否充分、引用是否正确，以及生成回答是否恰当地表达不确定性。

## Measured embedding comparison / 向量实测对比

The local embedding search returned three passages for `en-08` and `zh-08`; none states a maintenance interval. It returns nearest neighbors regardless of whether they answer the question. Similarity is not a calibrated probability or a safety signal.

本地向量检索对 `en-08` 和 `zh-08` 都返回三段资料，其中均没有维修周期。它总会返回最接近的内容，无法仅凭相似度确认是否有答案。相似度不是经过校准的概率，也不是安全指标。
