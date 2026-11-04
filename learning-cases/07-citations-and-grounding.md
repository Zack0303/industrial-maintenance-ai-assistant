# Case 07: A real filename is not proof / 案例 07：文件名正确不等于证据充分

The optional remote model has not been called in this project. A fake response in an offline test can illustrate a key distinction: `The pump is guaranteed safe [pump.txt]` contains a known filename, but the synthetic source does not support that claim. The filename checker can detect missing or unknown `.txt` references; it cannot prove every claim is supported, that all claims have citations, or that the source is trustworthy.

本项目尚未实际调用远程模型。离线测试使用的假回答可以说明一个区别：`The pump is guaranteed safe [pump.txt]` 包含已知文件名，但模拟资料并不支持这个结论。文件名检查可以发现缺失或未知的 `.txt` 引用，却无法证明每个结论都有证据、所有结论都附有引用，或来源可信。

This is a syntax check, not an answer-quality or industrial-safety certification. Real model performance must be assessed separately with authorized calls, labelled cases and expert review. / 这是格式检查，不是回答质量或工业安全认证；真实模型仍须在授权调用后，使用标注案例并由专家审核。
