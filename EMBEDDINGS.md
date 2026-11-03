# Local embeddings / 本地语义向量

Optional educational comparison; normal keyword search remains available without this model or dependencies. This implementation uses the Apache-2.0 multilingual model [sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2), fixed revision `e8f8c211226b894fcb81acc59f3b34ba3efd5f42`, Apple Silicon ARM64 quantized ONNX weights. A 384-dimensional mean-pooled embedding is calculated for each question and paragraph; cosine similarity ranks passages. There is no vector database and no trained no-answer threshold. The model is generic, not maintenance-specific.

Install locally once on an Apple Silicon Mac (network required for packages and approximately 118 MB model):

```bash
source .venv/bin/activate
python -m pip install -r requirements-embeddings.txt
python scripts/download_embedding_model.py
python evaluation/compare.py
streamlit run app.py
```

The download goes in ignored `.models/`; inference is local and makes no network requests. It is not automatically downloaded. The current ONNX artifact targets ARM64; other architectures require selecting and validating the appropriate model artifact. Dependencies are optional and the existing keyword path works without them. If dependencies or model are missing, UI shows an error; choose Keyword to continue.

**Limits:** Embeddings always rank available paragraphs even when none answers the question. Similarity is not confidence, truth, or evidence of safety. No model response or generated citation is evaluated. Review the displayed text and source. The small synthetic benchmark is not an industrial evaluation.

## Actual comparison, 2026-11-03

Using the pinned ARM64 quantized model with ONNX Runtime 1.19.2, tokenizers 0.21.4, NumPy 1.26.4, and the 16 existing synthetic questions:

| Method | English top-1 / top-3 | English correct no-match | 中文 top-1 / top-3 | 中文 correct no-match |
| --- | --- | --- | --- | --- |
| Keyword | 5/6 / 5/6 | 1/2 | 6/6 / 6/6 | 2/2 |
| Embeddings | 5/6 / 6/6 | 0/2 | 6/6 / 6/6 | 0/2 |

For `en-05` (electric drive overheating), keyword retrieval returned no passage, while semantic retrieval put the motor passage within the top three. For `en-06`, embeddings put the expected inlet-strainer paragraph second, so it missed top-1. For every unanswerable question, the embedding approach still returned passages. This is a ranking comparison, not an answerability test or evidence of safety.
