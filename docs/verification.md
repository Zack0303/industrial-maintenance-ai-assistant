# Offline verification / 离线验证

From the project root, with the full environment active, run:

```bash
python -B scripts/verify.py
```

The command runs the project's offline functional tests, reports optional-dependency skips, then evaluates the fixed 16-question synthetic keyword baseline. It compares aggregate top-1, top-3 and correct no-match counts against the recorded 2026-11-03 minimums, failing on a regression or an unexpected change in case IDs or group counts. It prints each individual case that did not meet top-1/no-match; the previously observed misses are not described as successful answers. A higher aggregate count is allowed, but the tiny set can mask an individual regression. It also reports descriptive keyword hint outcomes on the 24-case challenge without treating them as a pass threshold. Review detailed results and other datasets as well. If the local embedding model and optional packages are present, their comparison is reported separately without a quality threshold; if absent, it is explicitly skipped. An installed model that errors is a verification failure. No model is downloaded, paid API called or real data used.

Exit status 0 means the functional tests passed (with any skips reported) and the minimal keyword floors were met. It does **not** mean every case passed or that the system is accurate, safe, or ready for actual maintenance. The synthetic questions and labels were authored by the developer, not independently reviewed by an expert. LangGraph/MCP tests are skipped if their dependencies are missing; check the skip list before claiming these paths were tested.

在项目根目录激活完整环境后运行上面的命令。它会运行离线功能测试、列出跳过的可选功能，并对照既定的模拟关键词检索基线。单题未达预期会列出；基线汇总指标退步则命令失败。本地向量模型可用时额外展示对比，否则明确说明跳过。通过不表示每道题通过，也不表示工业准确性或安全性得到验证。
