"""Check filename references mechanically; this does not establish factual support."""
import re
from dataclasses import dataclass

CITATION = re.compile(r'\[([^\[\]\n]+\.txt)\]')


@dataclass(frozen=True)
class CitationCheck:
    status: str
    cited: tuple
    unknown: tuple


def check_citations(answer, passages):
    """Classify citation names, without judging whether a claim is supported."""
    names = set(p.source for p in passages)
    cited = tuple(dict.fromkeys(CITATION.findall(answer)))
    unknown = tuple(name for name in cited if name not in names)
    if not cited:
        status = 'missing'
    elif unknown:
        status = 'unknown_source'
    else:
        status = 'known_sources_only'
    return CitationCheck(status, cited, unknown)
