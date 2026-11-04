from pathlib import Path
import os
import asyncio
import streamlit as st
from qa import retrieve
from evidence_check import assess_documents
from citation_check import check_citations
from llm import generate
from embeddings import retrieve_semantic, EmbeddingUnavailable
from workflow_graph import run_graph, WorkflowUnavailable
from mock_mcp.client import lookup, MockMCPError

DATA = Path(__file__).parent / 'data'
TEXT = {
    'en': {
        'title': 'Maintenance document assistant',
        'caption': 'Prototype using synthetic examples. Evidence requires qualified human review; do not use as repair instructions.',
        'question': 'Describe a maintenance question', 'placeholder': 'What could cause pump vibration?',
        'remote': 'Use remote LLM (sends question and retrieved text; may incur charges)', 'search': 'Search',
        'empty': 'Enter a question.', 'none': 'No matching evidence found. Add relevant documents or ask a more specific question.',
        'no_key': 'No OPENAI_API_KEY found; showing local evidence.', 'summary': 'Generated summary',
        'failed': 'Remote generation failed; showing local evidence. Check network, model and credentials.',
        'mcp_required': 'Enter an equipment ID to search mock work orders; remote summary is paused.', 'mcp_conflict': 'The workflow equipment ID conflicts with the question. Mock lookup and remote summary are paused; verify the equipment.', 'mismatch': 'Some candidate documents mention equipment IDs other than the IDs in your question. Remote summary is paused; review each source and confirm the equipment.', 'cite_missing': 'No filename citation found in the generated summary; review the evidence.', 'cite_unknown': 'The summary cites a filename not among the retrieved documents; review the evidence.', 'cite_known': 'Cited filenames are among the retrieved documents; this does not verify the claims.', 'unverified': 'Candidate documents are unverified. A matching clue does not establish an answer; qualified human review is required.', 'missing_clue': 'The retrieved documents contain no explicit maintenance-interval clue. They may not answer the question; remote summary is paused. Check the sources or seek more information.', 'graph_mcp': 'Include synthetic MCP work orders in the workflow', 'graph_id': 'Workflow equipment ID (e.g. P-101)', 'graph': 'Use LangGraph workflow', 'graph_note': 'Workflow steps', 'review': 'Candidate evidence has not been reviewed.', 'graph_error': 'Workflow retrieval failed. Check your selected search method and dependencies.', 'mcp_title': 'Synthetic work-order lookup (MCP)', 'mcp_id': 'Equipment ID (e.g. P-101)', 'mcp_search': 'Find mock work orders', 'mcp_empty': 'No simulated work orders found.', 'mcp_invalid': 'Use an ID like P-101.', 'mcp_error': 'Mock MCP service is unavailable. Check the installation.', 'evidence': 'Retrieved evidence', 'score': 'similarity / keyword score', 'method': 'Search method', 'keyword': 'Keyword', 'semantic': 'Local embeddings', 'semantic_warning': 'Semantic search returns nearest passages even if they do not answer the question. Review evidence carefully.', 'error': 'Could not read the local documents:'},
    'zh': {
        'title': '设备维修文档助手',
        'caption': '本原型仅使用模拟示例。证据须由合格人员审核；请勿将其作为维修操作指令。',
        'question': '请输入维修问题', 'placeholder': '泵为什么会振动？',
        'remote': '使用远程大模型（发送问题及检索内容，可能产生费用）', 'search': '搜索',
        'empty': '请输入问题。', 'none': '没有找到匹配的资料。请补充相关文档或提出更具体的问题。',
        'no_key': '未检测到 OPENAI_API_KEY；显示本地证据。', 'summary': '生成的摘要',
        'failed': '远程生成失败，现显示本地证据。请检查网络、模型和密钥。',
        'mcp_required': '请输入设备编号以查询模拟工单；远程摘要已暂停。', 'mcp_conflict': '工作流设备编号与问题中的编号不一致。已暂停模拟工单查询及远程摘要，请核对设备。', 'mismatch': '部分候选文档提及的设备编号与问题中的编号不同。已暂停远程摘要，请逐一核对来源及设备。', 'cite_missing': '生成摘要没有找到文件名引用，请核对证据。', 'cite_unknown': '摘要引用了未检索到的文件，请核对证据。', 'cite_known': '引用文件名属于检索结果；这不能证明摘要内容有依据。', 'unverified': '候选文档尚未验证。出现相关线索不代表已有答案，仍须由合格人员审核。', 'missing_clue': '检索到的文档没有明确的维修周期线索，可能无法回答问题；已暂停远程摘要。请核对资料或补充信息。', 'graph_mcp': '在工作流中查询模拟 MCP 工单', 'graph_id': '工作流设备编号（例如 P-101）', 'graph': '使用 LangGraph 工作流', 'graph_note': '工作流步骤', 'review': '候选证据尚未经过人工审核。', 'graph_error': '工作流检索失败，请检查所选方法和依赖。', 'mcp_title': '模拟工单查询（MCP）', 'mcp_id': '设备编号（例如 P-101）', 'mcp_search': '查询模拟工单', 'mcp_empty': '没有找到模拟工单。', 'mcp_invalid': '请输入 P-101 这样的编号。', 'mcp_error': '模拟 MCP 服务不可用，请检查安装。', 'evidence': '检索到的证据', 'score': '相似度 / 关键词匹配分数', 'method': '检索方法', 'keyword': '关键词', 'semantic': '本地向量', 'semantic_warning': '向量搜索会返回最相近的段落，即使其中没有答案。请仔细核对证据。', 'error': '无法读取本地文档：'},
}
st.set_page_config(page_title='Maintenance document assistant')
language = st.selectbox('Language / 语言', ['English', '中文'])
lang = 'zh' if language == '中文' else 'en'
t = TEXT[lang]
st.title(t['title'])
st.caption(t['caption'])
method = st.selectbox(t['method'], [t['keyword'], t['semantic']])
if method == t['semantic']:
    st.info(t['semantic_warning'])
use_graph = st.checkbox(t['graph'], value=False)
include_mcp = st.checkbox(t['graph_mcp'], value=False) if use_graph else False
workflow_equipment = st.text_input(t['graph_id'], placeholder='P-101') if include_mcp else None
question = st.text_input(t['question'], placeholder=t['placeholder'])
use_llm = st.checkbox(t['remote'], value=False)
if st.button(t['search']):
    if not question.strip():
        st.warning(t['empty'])
    else:
        try:
            search = retrieve_semantic if method == t['semantic'] else retrieve
            if use_graph:
                result = run_graph(question, lang, DATA, retriever=search, equipment_id=workflow_equipment)
                st.caption(t['graph_note'] + ': ' + ' → '.join(result['steps']))
                if result['status'] == 'error':
                    st.error(t['graph_error'])
                passages = result['passages']
                if passages:
                    st.info(t['review'])
                if include_mcp:
                    st.subheader(t['mcp_title'])
                    tool_status = result.get('work_order_status')
                    if tool_status == 'equipment_required':
                        st.warning(t['mcp_required'])
                    elif tool_status == 'equipment_mismatch':
                        st.warning(t['mcp_conflict'])
                    elif tool_status == 'error':
                        st.error(t['mcp_error'])
                    elif tool_status == 'invalid_input':
                        st.warning(t['mcp_invalid'])
                    elif tool_status == 'no_records':
                        st.info(t['mcp_empty'])
                    elif tool_status == 'ok':
                        for record in result['work_orders']:
                            st.json(record)
                        st.info(t['review'])
            else:
                passages = search(question, DATA / 'zh' if lang == 'zh' else DATA)
            if not passages:
                if not use_graph or result['status'] == 'no_evidence':
                    st.info(t['none'])
            else:
                hint = assess_documents(question, passages)
                if hint.code == 'equipment_mismatch':
                    st.warning(t['mismatch'])
                elif hint.code == 'interval_clue_missing':
                    st.warning(t['missing_clue'])
                else:
                    st.info(t['unverified'])
                if use_llm and not hint.block_generation and not (use_graph and include_mcp and result.get('work_order_status') in ('equipment_mismatch', 'equipment_required')):
                    key = os.getenv('OPENAI_API_KEY', '')
                    if not key:
                        st.warning(t['no_key'])
                    else:
                        try:
                            answer = generate(question, passages, key, os.getenv('OPENAI_MODEL', 'gpt-4o-mini'), language=lang)
                            st.subheader(t['summary'])
                            st.write(answer)
                            citation = check_citations(answer, passages)
                            if citation.status == 'missing':
                                st.warning(t['cite_missing'])
                            elif citation.status == 'unknown_source':
                                st.warning(t['cite_unknown'])
                            else:
                                st.info(t['cite_known'])
                        except RuntimeError:
                            st.warning(t['failed'])
                st.subheader(t['evidence'])
                for p in passages:
                    st.markdown('**{}** — {} {}'.format(p.source, t['score'], p.score))
                    st.text(p.text)
        except WorkflowUnavailable:
            st.warning(t['graph_error'])
        except EmbeddingUnavailable as exc:
            st.warning(str(exc))
        except (OSError, UnicodeError):
            st.error(t['error'])

# MCP is a separate explicit lookup; no real work-order system is connected.
st.divider()
st.subheader(t['mcp_title'])
equipment = st.text_input(t['mcp_id'], placeholder='P-101')
if st.button(t['mcp_search']):
    if not equipment.strip():
        st.warning(t['mcp_required'])
        st.stop()
    try:
        result = asyncio.run(lookup(equipment))['result']
        if result['status'] == 'invalid_input':
            st.warning(t['mcp_invalid'])
        elif not result['records']:
            st.info(t['mcp_empty'])
        else:
            for record in result['records']:
                st.json(record)
            st.info(t['review'])
    except MockMCPError:
        st.error(t['mcp_error'])
