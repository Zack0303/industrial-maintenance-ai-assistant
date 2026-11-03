from pathlib import Path
import os
import streamlit as st
from qa import retrieve
from llm import generate
from embeddings import retrieve_semantic, EmbeddingUnavailable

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
        'evidence': 'Retrieved evidence', 'score': 'similarity / keyword score', 'method': 'Search method', 'keyword': 'Keyword', 'semantic': 'Local embeddings', 'semantic_warning': 'Semantic search returns nearest passages even if they do not answer the question. Review evidence carefully.', 'error': 'Could not read the local documents:'},
    'zh': {
        'title': '设备维修文档助手',
        'caption': '本原型仅使用模拟示例。证据须由合格人员审核；请勿将其作为维修操作指令。',
        'question': '请输入维修问题', 'placeholder': '泵为什么会振动？',
        'remote': '使用远程大模型（发送问题及检索内容，可能产生费用）', 'search': '搜索',
        'empty': '请输入问题。', 'none': '没有找到匹配的资料。请补充相关文档或提出更具体的问题。',
        'no_key': '未检测到 OPENAI_API_KEY；显示本地证据。', 'summary': '生成的摘要',
        'failed': '远程生成失败，现显示本地证据。请检查网络、模型和密钥。',
        'evidence': '检索到的证据', 'score': '相似度 / 关键词匹配分数', 'method': '检索方法', 'keyword': '关键词', 'semantic': '本地向量', 'semantic_warning': '向量搜索会返回最相近的段落，即使其中没有答案。请仔细核对证据。', 'error': '无法读取本地文档：'},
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
question = st.text_input(t['question'], placeholder=t['placeholder'])
use_llm = st.checkbox(t['remote'], value=False)
if st.button(t['search']):
    if not question.strip():
        st.warning(t['empty'])
    else:
        try:
            search = retrieve_semantic if method == t['semantic'] else retrieve
            passages = search(question, DATA / 'zh' if lang == 'zh' else DATA)
            if not passages:
                st.info(t['none'])
            else:
                if use_llm:
                    key = os.getenv('OPENAI_API_KEY', '')
                    if not key:
                        st.warning(t['no_key'])
                    else:
                        try:
                            answer = generate(question, passages, key, os.getenv('OPENAI_MODEL', 'gpt-4o-mini'), language=lang)
                            st.subheader(t['summary'])
                            st.write(answer)
                        except RuntimeError:
                            st.warning(t['failed'])
                st.subheader(t['evidence'])
                for p in passages:
                    st.markdown('**{}** — {} {}'.format(p.source, t['score'], p.score))
                    st.text(p.text)
        except EmbeddingUnavailable as exc:
            st.warning(str(exc))
        except (OSError, UnicodeError):
            st.error(t['error'])
