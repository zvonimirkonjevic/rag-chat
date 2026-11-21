"""End-to-end tests of the composed Streamlit page (auth + chat + echo)."""
from pathlib import Path

import pytest
import streamlit_authenticator as stauth
import yaml
from streamlit.testing.v1 import AppTest

APP_PATH = Path(__file__).resolve().parents[1] / "src" / "main.py"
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
