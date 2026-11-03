"""Optional local deterministic LangGraph evidence workflow; no model or tools."""
from pathlib import Path
from typing import Callable, List, TypedDict

from qa import Passage, retrieve


class WorkflowUnavailable(RuntimeError):
    """The optional workflow dependency is not installed."""


class WorkflowState(TypedDict, total=False):
    question: str
    language: str
    passages: List[Passage]
    status: str
    review_status: str
    steps: List[str]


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


def run_graph(question, language, data_root, retriever: Callable = retrieve):
    """Run actual LangGraph locally. Returned candidates have not been reviewed."""
    try:
        from langgraph.graph import END, START, StateGraph
        from langsmith import tracing_context
    except ImportError as exc:
        raise WorkflowUnavailable('Install requirements-langgraph.txt to use the graph workflow.') from exc
    builder = StateGraph(WorkflowState)
    builder.add_node('validate', _validate)
    builder.add_node('retrieve', lambda state: _retrieve(state, Path(data_root), retriever))
    for status in ('error', 'candidates', 'no_evidence'):
        builder.add_node(status, lambda state, result=status: _finish(state, result))
        builder.add_edge(status, END)
    builder.add_edge(START, 'validate')
    builder.add_conditional_edges('validate', lambda state: 'retrieve' if state['status'] == 'valid' else END)
    builder.add_conditional_edges('retrieve', _route)
    graph = builder.compile()
    # Suppress tracing even if a developer's environment enables LangSmith.
    with tracing_context(enabled=False):
        return graph.invoke({'question': question, 'language': language})
