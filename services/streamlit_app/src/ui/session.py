"""The chat session id that ties uploaded documents to the current conversation."""
import uuid

import streamlit as st


def get_session_id() -> str:
    """Get the current chat session id, starting a new session on first use."""
    return st.session_state.setdefault("session_id", str(uuid.uuid4()))


def new_session() -> None:
    """Start a new chat session; documents of the previous one are no longer listed."""
    st.session_state.pop("session_id", None)
