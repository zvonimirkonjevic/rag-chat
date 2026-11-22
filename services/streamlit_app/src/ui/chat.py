"""Chat UI that answers from the documents uploaded in the current session."""
import streamlit as st

from api_client import ApiError, chat
from ui.session import get_session_id

Message = dict[str, str]


def clear_history() -> None:
    """Forget the chat history; the session's documents are kept."""
    st.session_state.pop("messages", None)


def render_chat() -> None:
    """Render the message history, a sidebar button to clear it, and answer each new prompt."""
    history: list[Message] = st.session_state.setdefault("messages", [])

    for message in history:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    if prompt := st.chat_input("Ask something"):
        history.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        with st.chat_message("assistant"):
            try:
                with st.spinner("Thinking..."):
                    reply = chat(get_session_id(), history)
            except ApiError as e:
                # Not added to the history, so the user can resend without a broken turn in it.
                st.error(f"Could not get an answer: {e}")
            else:
                st.markdown(reply)
                history.append({"role": "assistant", "content": reply})

    st.sidebar.button(
        "Clear chat",
        key="clear_chat",
        on_click=clear_history,
        width="stretch",
    )
