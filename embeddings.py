"""Optional local ONNX semantic search. No download or network access during search."""
from functools import lru_cache
from pathlib import Path
import re
from qa import Passage

MODEL_PATH = Path(__file__).resolve().parent / '.models' / 'multilingual-minilm'


class EmbeddingUnavailable(RuntimeError):
    pass


@lru_cache(maxsize=1)
def load_runtime(model_file, tokenizer_file):
    import onnxruntime as ort
    from tokenizers import Tokenizer
    tokenizer = Tokenizer.from_file(str(tokenizer_file))
    tokenizer.enable_truncation(max_length=128)
    tokenizer.enable_padding()
    options = ort.SessionOptions()
    options.intra_op_num_threads = 1
    session = ort.InferenceSession(str(model_file), sess_options=options, providers=['CPUExecutionProvider'])
    return tokenizer, session


def retrieve_semantic(question, directory, limit=3, model_path=MODEL_PATH):
    if not question.strip() or limit <= 0:
        return []
    root = Path(directory)
    if not root.is_dir():
        return []
    passages = []
    for file in sorted(root.glob('*.txt')):
        for paragraph in re.split(r'\n\s*\n', file.read_text(encoding='utf-8').strip()):
            if paragraph.strip():
                passages.append((file.name, paragraph.strip()))
    if not passages:
        return []
    try:
        import numpy as np
        import onnxruntime as ort
        from tokenizers import Tokenizer
    except ImportError as exc:
        raise EmbeddingUnavailable('Install requirements-embeddings.txt to enable local embeddings.') from exc
    model_path = Path(model_path)
    model_file = model_path / 'onnx' / 'model_qint8_arm64.onnx'
    tokenizer_file = model_path / 'tokenizer.json'
    if not model_file.is_file() or not tokenizer_file.is_file():
        raise EmbeddingUnavailable('Local model missing. Run python scripts/download_embedding_model.py first.')
    try:
        tokenizer, session = load_runtime(model_file, tokenizer_file)
        encodings = tokenizer.encode_batch([question] + [p[1] for p in passages])
        ids = np.array([e.ids for e in encodings], dtype=np.int64)
        mask = np.array([e.attention_mask for e in encodings], dtype=np.int64)
        inputs = {'input_ids': ids, 'attention_mask': mask, 'token_type_ids': np.zeros_like(ids)}
        inputs = {x.name: inputs[x.name] for x in session.get_inputs()}
        embeddings = session.run(None, inputs)[0]
        weights = mask[:, :, None]
        vectors = (embeddings * weights).sum(axis=1) / np.maximum(weights.sum(axis=1), 1)
        norms = np.linalg.norm(vectors, axis=1)
        similarities = vectors[1:] @ vectors[0] / np.maximum(norms[1:] * norms[0], 1e-12)
    except Exception as exc:
        raise EmbeddingUnavailable('Could not load or run local embedding model: {}'.format(exc)) from exc
    ranking = sorted(range(len(passages)), key=lambda i: -float(similarities[i]))[:limit]
    return [Passage(passages[i][0], passages[i][1], float(similarities[i])) for i in ranking]
