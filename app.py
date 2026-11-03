from pathlib import Path
import os
import streamlit as st
from qa import retrieve, local_answer
from llm import generate

DATA = Path(__file__).parent / 'data'
st.set_page_config(page_title='Maintenance document assistant')
st.title('Maintenance document assistant')
st.caption('Prototype using synthetic examples. Evidence requires qualified human review; do not use as repair instructions.')
question = st.text_input('Describe a maintenance question', placeholder='What could cause pump vibration?')
use_llm = st.checkbox('Use remote LLM (sends question and retrieved text; may incur charges)', value=False)
if st.button('Search'):
    if not question.strip():
        st.warning('Enter a question.')
    else:
        try:
            passages = retrieve(question, DATA)
            if not passages:
                st.info(local_answer(passages))
            else:
                if use_llm:
                    key = os.getenv('OPENAI_API_KEY', '')
                    if not key:
                        st.warning('No OPENAI_API_KEY found; showing local evidence.')
                    else:
                        try:
                            st.subheader('Generated summary')
                            st.write(generate(question, passages, key, os.getenv('OPENAI_MODEL', 'gpt-4o-mini')))
                        except RuntimeError as exc:
                            st.warning(str(exc))
                st.subheader('Retrieved evidence')
                for p in passages:
                    st.markdown('**{}** — keyword score {}'.format(p.source, p.score))
                    st.text(p.text)
        except (OSError, UnicodeError) as exc:
            st.error('Could not read the local documents: {}'.format(exc))
