"""Transparent, deliberately narrow evidence hints; never a sufficiency verdict.

Only inspects retrieved document passages, not MCP work orders. A pattern match
cannot establish meaning, truth, equipment fit, safety, or source completeness.
"""
import re
from dataclasses import dataclass

# One targeted guard for maintenance cadence questions, not a general classifier.
INTERVAL_QUESTION = re.compile(
    r'\b(?:maintenance|service|inspection)\s+(?:intervals?|frequenc(?:y|ies)|schedule)\b'
    r'|\bhow\s+often\b|维护周期|维修周期|保养周期|检修周期|检查周期|多久(?:维护|维修|保养|检修|检查)|(?:维护|维修|保养|检修|检查).*多久',
    re.I,
)
# Only explicit identifiers in this simple form are compared; this is not entity resolution.
EQUIPMENT_ID = re.compile(r'(?<![a-z0-9])[a-z]{1,3}-[0-9]{3}(?![a-z0-9])', re.I)
INTERVAL_CLUE = re.compile(
    r'\b(?:maintenance|service|inspection)\s+(?:intervals?|frequenc(?:y|ies)|schedule)\b'
    r'|\bevery\s+\d+\s*(?:hours?|days?|weeks?|months?|years?)\b'
    r'|维护周期|维修周期|保养周期|检修周期|检查周期|每\s*\d+\s*(?:小时|天|周|个月|月|年)',
    re.I,
)


@dataclass(frozen=True)
class EvidenceHint:
    code: str
    # This is a conservative guard against one obvious missing clue, not approval.
    block_generation: bool


def assess_documents(question, passages):
    """Return an interpretable hint, never a determination of sufficiency."""
    if not passages:
        return EvidenceHint('no_documents', True)
    requested_ids = {value.upper() for value in EQUIPMENT_ID.findall(question)}
    source_ids = {value.upper() for p in passages for value in EQUIPMENT_ID.findall(p.text)}
    # Any explicitly conflicting ID triggers review, including mixed candidates.
    # A shared ID is never proof of relevance or sufficient evidence.
    if requested_ids and (source_ids - requested_ids):
        return EvidenceHint('equipment_mismatch', True)
    if INTERVAL_QUESTION.search(question) and not any(INTERVAL_CLUE.search(p.text) for p in passages):
        return EvidenceHint('interval_clue_missing', True)
    return EvidenceHint('unverified', False)
