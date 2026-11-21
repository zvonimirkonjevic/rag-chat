"""Username/password login backed by streamlit-authenticator.

Credentials come from a YAML file (see `auth.example.yaml`) whose location is
read from `AUTH_CONFIG_PATH`, defaulting to `auth.yaml` next to `src/`.
"""
import os
from collections.abc import Callable
from pathlib import Path

import streamlit as st
import streamlit_authenticator as stauth
import yaml

DEFAULT_CONFIG_PATH = Path(__file__).resolve().parents[2] / "auth.yaml"


def _load_authenticator(config_path: Path) -> stauth.Authenticate:
    """Build the authenticator from a YAML credentials file.

    The config is passed as a dict rather than a path because, given a path,
    streamlit-authenticator writes login state back into the file.

    Args:
        config_path: Location of the YAML credentials file.

    Returns:
        An authenticator that checks bcrypt-hashed passwords.
    """
    config = yaml.safe_load(config_path.read_text())
    return stauth.Authenticate(
        config["credentials"],
        cookie_name=config["cookie"]["name"],
        cookie_key=config["cookie"]["key"],
        cookie_expiry_days=config["cookie"]["expiry_days"],
        # Refuse plaintext passwords so the config only ever holds hashes.
        auto_hash=False,
    )


def require_login(on_logout: Callable[[], None] | None = None) -> str:
    """Gate the rest of the page behind a login form.

    Renders the login form until the user signs in, then a sidebar with the
    user's name and a logout button. Halts the script run while signed out,
    so code after this call only executes for an authenticated user.

    Args:
        on_logout: Called when the user logs out, before their session is
            cleared; use it to drop any per-user state the page keeps.

    Returns:
        The signed-in user's display name.
    """
    config_path = Path(os.environ.get("AUTH_CONFIG_PATH", DEFAULT_CONFIG_PATH))
    authenticator = _load_authenticator(config_path)
    authenticator.login()

    status = st.session_state.get("authentication_status")
    if status is False:
        st.error("Username or password is incorrect")
    if not status:
        st.stop()

    st.sidebar.write(f"Signed in as **{st.session_state['name']}**")
    authenticator.logout(
        location="sidebar",
        # The library only exposes the deprecated flag; Streamlit maps it to width="stretch".
        use_container_width=True,
        callback=(lambda _: on_logout()) if on_logout else None,
    )
    # A logout click clears the status during this run; rerun to show the login form.
    if not st.session_state.get("authentication_status"):
        st.rerun()

    return st.session_state["name"]
