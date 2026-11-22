"""End-to-end tests of the composed Streamlit page (auth + chat), with the API faked."""
from pathlib import Path

import pytest
import streamlit_authenticator as stauth
import yaml
from streamlit.testing.v1 import AppTest

SRC_PATH = Path(__file__).resolve().parents[1] / "src"
APP_PATH = SRC_PATH / "main.py"
USERNAME = "tester"
PASSWORD = "correct-horse"


@pytest.fixture
def app(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> AppTest:
    """Run the app against a throwaway credentials file, signed out."""
    config = {
        "cookie": {"name": "test_auth", "key": "test-key-" + "x" * 32, "expiry_days": 1},
        "credentials": {
            "usernames": {
                USERNAME: {
                    "email": "tester@example.com",
                    "first_name": "Test",
                    "last_name": "User",
                    "password": stauth.Hasher.hash(PASSWORD),
                }
            }
        },
    }
    config_path = tmp_path / "auth.yaml"
    config_path.write_text(yaml.safe_dump(config))
    monkeypatch.setenv("AUTH_CONFIG_PATH", str(config_path))

    # AppTest runs the script in this process, so the app imports this same module.
    monkeypatch.syspath_prepend(str(SRC_PATH))
    import ui.chat

    def fake_chat(session_id: str, messages: list[dict[str, str]]) -> str:
        return f"Echo: {messages[-1]['content']}"

    monkeypatch.setattr(ui.chat, "chat", fake_chat)
    return AppTest.from_file(str(APP_PATH), default_timeout=30).run()


def _log_in(at: AppTest, password: str) -> None:
    at.text_input[0].input(USERNAME)
    at.text_input[1].input(password)
    at.button[0].click().run()


def test_wrong_password_shows_error_and_hides_chat(app: AppTest):
    _log_in(app, "wrong-password")

    assert [e.value for e in app.error] == ["Username or password is incorrect"]
    assert len(app.chat_input) == 0


def test_session_chats_then_logout_clears_history(app: AppTest):
    _log_in(app, PASSWORD)
    assert "Signed in as **Test User**" in [m.value for m in app.sidebar.markdown]

    app.chat_input[0].set_value("hello").run()
    assert [(m.name, m.markdown[0].value) for m in app.chat_message] == [
        ("user", "hello"),
        ("assistant", "Echo: hello"),
    ]

    app.button(key="Logout").click().run()
    assert len(app.chat_input) == 0
    assert [t.label for t in app.text_input] == ["Username", "Password"]

    _log_in(app, PASSWORD)
    assert len(app.chat_message) == 0


def test_clear_chat_button_empties_history(app: AppTest):
    _log_in(app, PASSWORD)
    app.chat_input[0].set_value("hello").run()
    assert len(app.chat_message) == 2

    app.button(key="clear_chat").click().run()
    assert len(app.chat_message) == 0


def test_failed_reply_shows_error_and_is_not_kept(app: AppTest, monkeypatch: pytest.MonkeyPatch):
    import ui.chat
    from api_client import ApiError

    def failing_chat(session_id: str, messages: list[dict[str, str]]) -> str:
        raise ApiError("API unreachable")

    monkeypatch.setattr(ui.chat, "chat", failing_chat)
    _log_in(app, PASSWORD)
    app.chat_input[0].set_value("hello").run()

    assert [e.value for e in app.error] == ["Could not get an answer: API unreachable"]
    assert app.session_state["messages"] == [{"role": "user", "content": "hello"}]
