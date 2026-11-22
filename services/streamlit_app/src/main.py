"""Streamlit entrypoint that composes auth, chat and files into one app.

Swap or drop any piece here without touching the others.
"""
import streamlit as st

from responders import echo
from ui.auth import require_login
from ui.chat import clear_history, render_chat
from ui.files import render_files
from ui.session import new_session

st.set_page_config(page_title="RAG Chat")


def reset_user_state() -> None:
    # The next user signing in on this browser must not see this user's chat or files.
    clear_history()
    new_session()


# Created before the login block so the page links are drawn above it.
page_links = st.sidebar.container()
require_login(on_logout=reset_user_state)


def chat_page() -> None:
    # Separates the chat's sidebar controls from the login block above.
    st.sidebar.divider()
    render_chat(echo)


pages = [
    st.Page(chat_page, title="Chat", icon=":material/chat:", url_path="chat", default=True),
    st.Page(render_files, title="Files", icon=":material/description:", url_path="files"),
]
# Streamlit's sidebar navigation always draws a separator under its links, so
# it is hidden and the links are rendered here instead.
current_page = st.navigation(pages, position="hidden")
for page in pages:
    page_links.page_link(page)
current_page.run()
