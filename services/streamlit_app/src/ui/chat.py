"""Chat UI that delegates reply generation to a pluggable responder."""
from collections.abc import Callable

import streamlit as st

Message = dict[str, str]
Responder = Callable[[list[Message]], str]
"""Takes the full history, ending with the latest user message, and returns the reply."""

_HISTORY_KEY = "messages"


def clear_history() -> None:
    """Forget the current session's chat history."""
    st.session_state.pop(_HISTORY_KEY, None)


def render_chat(respond: Responder) -> None:
    """Render the message history, a sidebar button to clear it, and answer each new prompt.

    Args:
        respond: Produces the assistant reply for the history so far.
    """
    history: list[Message] = st.session_state.setdefault(_HISTORY_KEY, [])

    for message in history:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    if prompt := st.chat_input("Ask something"):
        history.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        reply = respond(history)
        history.append({"role": "assistant", "content": reply})
        with st.chat_message("assistant"):
            st.markdown(reply)

    st.sidebar.button(
        "Clear chat",
        key="clear_chat",
        on_click=clear_history,
        width="stretch",
    )
