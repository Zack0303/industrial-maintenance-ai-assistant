"""Optional local LangGraph evidence workflow and synthetic MCP lookup."""
from pathlib import Path
import asyncio
from typing import Callable, List, TypedDict

from qa import Passage, retrieve
from evidence_check import EQUIPMENT_ID


class WorkflowUnavailable(RuntimeError):
    """The optional workflow dependency is not installed."""


class WorkflowState(TypedDict, total=False):
    question: str
    language: str
    passages: List[Passage]
    status: str
    review_status: str
    steps: List[str]
    equipment_id: str
    work_order_status: str
    work_orders: list


def _validate(state):
    if state.get('language') not in ('en', 'zh'):
        return {'status': 'invalid_language', 'passages': [], 'review_status': 'not_reviewed', 'steps': ['validate']}
    if not state.get('question', '').strip():
        return {'status': 'empty_question', 'passages': [], 'review_status': 'not_reviewed', 'steps': ['validate']}
    return {'status': 'valid', 'passages': [], 'review_status': 'not_reviewed', 'steps': ['validate']}


def _retrieve(state, data_root, retriever):
    path = data_root / 'zh' if state['language'] == 'zh' else data_root
    try:
        passages = retriever(state['question'], path)
    except Exception:
        # Distinct from no evidence; preserve a safe and unambiguous status.
        return {'status': 'retrieval_error', 'passages': [], 'steps': state['steps'] + ['retrieve']}
    return {'status': 'retrieved', 'passages': passages, 'steps': state['steps'] + ['retrieve']}


def _route(state):
    if state['status'] == 'retrieval_error':
        return 'error'
    return 'candidates' if state['passages'] else 'no_evidence'


def _finish(state, status):
    return {'status': status, 'review_status': 'not_reviewed', 'steps': state['steps'] + [status]}


def run_direct(question, language, data_root, retriever: Callable = retrieve):
    """Plain-Python comparison with the same nodes and branches as the graph."""
    state = {'question': question, 'language': language}
    state.update(_validate(state))
    if state['status'] != 'valid':
        return state
    state.update(_retrieve(state, Path(data_root), retriever))
    state.update(_finish(state, _route(state)))
    return state


def _lookup_work_orders(state, lookup_fn):
    # Separate document and tool status: an unavailable tool is not an empty lookup.
    equipment = state['equipment_id'].strip().upper()
    requested = {value.upper() for value in EQUIPMENT_ID.findall(state['question'])}
    # Never silently guess an ID or combine explicitly different equipment.
    if not equipment:
        return {'work_order_status': 'equipment_required', 'work_orders': [],
                'steps': state['steps'] + ['mcp_work_orders']}
    if EQUIPMENT_ID.fullmatch(equipment) and requested and requested != {equipment}:
        return {'work_order_status': 'equipment_mismatch', 'work_orders': [],
                'steps': state['steps'] + ['mcp_work_orders']}
    try:
        response = asyncio.run(lookup_fn(equipment))
        result = response['result']
        if result['status'] == 'invalid_input':
            status, records = 'invalid_input', []
        elif result['status'] == 'ok' and isinstance(result['records'], list):
            records = result['records']
            status = 'ok' if records else 'no_records'
        else:
            raise ValueError('Unexpected MCP result')
    except Exception:
        status, records = 'error', []
    return {'work_order_status': status, 'work_orders': records,
            'steps': state['steps'] + ['mcp_work_orders']}


def run_graph(question, language, data_root, retriever: Callable = retrieve,
              equipment_id=None, lookup_fn=None):
    """Run graph. Set equipment_id to explicitly request synthetic MCP lookup.

    The MCP result is a separate, untrusted candidate source; document status and
    review_status are unchanged by tool availability. No lookup occurs by default.
    """
    try:
        from langgraph.graph import END, START, StateGraph
        from langsmith import tracing_context
    except ImportError as exc:
        raise WorkflowUnavailable('Install requirements-langgraph.txt to use the graph workflow.') from exc
    if lookup_fn is None and equipment_id is not None:
        from mock_mcp.client import lookup as lookup_fn
    builder = StateGraph(WorkflowState)
    builder.add_node('validate', _validate)
    builder.add_node('retrieve', lambda state: _retrieve(state, Path(data_root), retriever))
    for status in ('error', 'candidates', 'no_evidence'):
        builder.add_node(status, lambda state, result=status: _finish(state, result))
        builder.add_conditional_edges(status, lambda state: 'mcp_work_orders' if state.get('equipment_id') is not None else END)
    if equipment_id is not None:
        builder.add_node('mcp_work_orders', lambda state: _lookup_work_orders(state, lookup_fn))
        builder.add_edge('mcp_work_orders', END)
    builder.add_edge(START, 'validate')
    builder.add_conditional_edges('validate', lambda state: 'retrieve' if state['status'] == 'valid' else END)
    builder.add_conditional_edges('retrieve', _route)
    graph = builder.compile()
    # Suppress tracing even if a developer's environment enables LangSmith.
    with tracing_context(enabled=False):
        initial = {'question': question, 'language': language}
        if equipment_id is not None:
            initial['equipment_id'] = equipment_id
        return graph.invoke(initial)
