"""Small local document retrieval layer; synthetic evidence only by default."""
from dataclasses import dataclass
from pathlib import Path
import re

TOKEN = re.compile(r"[a-z0-9]+", re.I)
STOP = frozenset('a an and are as at be by can do does for from how i in is it of on or should that the this to what when with'.split())

@dataclass(frozen=True)
class Passage:
    source: str
    text: str
    score: int


def tokens(text):
    return [t for t in TOKEN.findall(text.lower()) if t not in STOP]


def retrieve(question, directory, limit=3):
    """Rank paragraphs by distinct shared keywords; deterministic ties by source/order."""
    terms = set(tokens(question))
    if not terms or limit <= 0:
        return []
    root = Path(directory)
    if not root.is_dir():
        return []
    results = []
    for file in sorted(root.glob('*.txt')):
        for paragraph in re.split(r'\n\s*\n', file.read_text(encoding='utf-8').strip()):
            score = len(terms & set(tokens(paragraph)))
            if paragraph and score:
                results.append(Passage(file.name, paragraph.strip(), score))
    return sorted(results, key=lambda p: -p.score)[:limit]


def local_answer(passages):
    if not passages:
        return 'No matching evidence found. Add relevant documents or ask a more specific question.'
    return '\n\n'.join('[{}] {}'.format(p.source, p.text) for p in passages)
