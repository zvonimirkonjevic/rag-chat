"""Streamlit entrypoint that composes auth, chat and a responder into one page.

Swap or drop any piece here without touching the others.
"""
import streamlit as st

from responders import echo
from ui.auth import require_login
from ui.chat import clear_history, render_chat

st.set_page_config(page_title="RAG Chat")
st.title("RAG Chat")

require_login(on_logout=clear_history)
st.sidebar.divider()
render_chat(echo)
