"""Streamlit chat interface for RAG FIAP."""
import uuid

import streamlit as st

from agent.graph import ask

st.set_page_config(
    page_title="RAG FIAP — Assistente de Estudos",
    page_icon="📚",
    layout="wide",
)

# ── Session state ─────────────────────────────────────────────────────────────

if "session_id" not in st.session_state:
    st.session_state.session_id = str(uuid.uuid4())
if "messages" not in st.session_state:
    st.session_state.messages = []

# ── Sidebar ───────────────────────────────────────────────────────────────────

with st.sidebar:
    st.title("📚 RAG FIAP")
    st.caption("Assistente de estudos — Marcos FIAP Data Science")
    st.divider()
    if st.button("Nova conversa", use_container_width=True):
        st.session_state.session_id = str(uuid.uuid4())
        st.session_state.messages = []
        st.rerun()
    st.divider()
    st.caption(f"Sessão: `{st.session_state.session_id[:8]}...`")

# ── Main ──────────────────────────────────────────────────────────────────────

st.title("📚 Assistente de Estudos FIAP")
st.caption("Pergunte sobre os materiais do curso. As respostas são baseadas exclusivamente nos PDFs indexados.")

# Render history
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if msg.get("sources"):
            with st.expander("Fontes citadas"):
                for i, src in enumerate(msg["sources"], 1):
                    st.markdown(f"**[{i}]** `{src['file']}` — Fase: *{src['subject']}* | Pág. {src.get('page', '?')} | Score: {src['score']:.3f}")
        if msg.get("warning"):
            st.warning(msg["warning"])

# Input
if prompt := st.chat_input("Sua dúvida sobre o curso..."):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        with st.spinner("Buscando nos materiais..."):
            result = ask(prompt)

        answer = result["answer"]
        sources = result.get("sources", [])
        blocked_by = result.get("blocked_by")
        in_scope = result.get("in_scope", True)

        warning = None
        if blocked_by:
            warning = f"Pergunta bloqueada pelo guardrail: `{blocked_by}`"
        elif not in_scope:
            warning = "Pergunta fora do escopo dos materiais indexados."

        st.markdown(answer)

        if sources:
            with st.expander("Fontes citadas"):
                for i, src in enumerate(sources, 1):
                    st.markdown(f"**[{i}]** `{src['file']}` — Fase: *{src['subject']}* | Pág. {src.get('page', '?')} | Score: {src['score']:.3f}")

        if warning:
            st.warning(warning)

    msg_entry = {
        "role": "assistant",
        "content": answer,
        "sources": sources,
        "warning": warning,
    }
    st.session_state.messages.append(msg_entry)
