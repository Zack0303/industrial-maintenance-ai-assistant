# Architecture

The README contains the canonical current-versus-target Mermaid diagram. Current: Streamlit invokes deterministic keyword overlap on paragraphs in local text files; source filenames and excerpts are displayed. Optionally, after explicit opt-in and with a key, the question and retrieved passages go to an OpenAI endpoint. Network errors fall back to the evidence. The system does not validate model claims or citations. Target embeddings, RAG, orchestration, and MCP are proposals, not implemented components.
