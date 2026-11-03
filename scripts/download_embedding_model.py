"""Explicit one-time download; inference never contacts Hugging Face."""
from pathlib import Path
from huggingface_hub import snapshot_download

ROOT = Path(__file__).resolve().parents[1]
MODEL = 'sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2'
REVISION = 'e8f8c211226b894fcb81acc59f3b34ba3efd5f42'
target = ROOT / '.models' / 'multilingual-minilm'
print('Downloading {} at {} to {}'.format(MODEL, REVISION, target))
snapshot_download(repo_id=MODEL, revision=REVISION, allow_patterns=['tokenizer.json', 'onnx/model_qint8_arm64.onnx'], local_dir=target)
