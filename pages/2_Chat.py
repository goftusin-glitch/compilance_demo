from __future__ import annotations

import streamlit as st

from src import config, qa, store

st.set_page_config(page_title="Compliance Chat", page_icon="chat", layout="wide")
store.init_db()

st.title("Compliance Q&A Assistant")
st.caption(
    "Ask natural-language questions about your ingested shipping documents. "
    "The assistant combines structured database lookups with retrieval over document text."
)

if not config.OPENAI_API_KEY:
    st.error("OPENAI_API_KEY is not set. Add it to `.env` and restart.")
    st.stop()

with st.sidebar:
    st.subheader("Try asking")
    suggestions = [
        "Which registrations are expiring soon?",
        "Summarize the recent compliance circular.",
        "What action items are pending?",
        "What recurring issues appear in recent reports?",
    ]
    for s in suggestions:
        if st.button(s, use_container_width=True):
            st.session_state["pending_query"] = s
    if st.button("Clear conversation", use_container_width=True):
        st.session_state["chat_history"] = []
        st.rerun()

if "chat_history" not in st.session_state:
    st.session_state["chat_history"] = []

for msg in st.session_state["chat_history"]:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if msg.get("sources"):
            with st.expander("Sources"):
                for src in msg["sources"]:
                    st.write(f"- {src['filename']} (chunk {src['chunk_index']}, score {src['score']})")

prompt = st.chat_input("Ask a compliance question...")
if not prompt and "pending_query" in st.session_state:
    prompt = st.session_state.pop("pending_query")

if prompt:
    st.session_state["chat_history"].append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)
    with st.chat_message("assistant"):
        with st.spinner("Thinking..."):
            try:
                ans = qa.answer(prompt, history=st.session_state["chat_history"][:-1])
                st.markdown(ans.text)
                if ans.sources:
                    with st.expander("Sources"):
                        for src in ans.sources:
                            st.write(f"- {src['filename']} (chunk {src['chunk_index']}, score {src['score']})")
                st.session_state["chat_history"].append(
                    {"role": "assistant", "content": ans.text, "sources": ans.sources}
                )
            except Exception as exc:
                st.error(f"Failed: {exc}")
