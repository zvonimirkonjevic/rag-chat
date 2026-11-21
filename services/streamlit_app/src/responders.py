"""Reply generators that plug into `ui.chat.render_chat`."""
from ui.chat import Message


def echo(history: list[Message]) -> str:
    """Repeat the latest user message; a placeholder until the API has a chat endpoint."""
    return f"Echo: {history[-1]['content']}"
