"""Chat endpoint: answer from the session's documents."""
from fastapi import APIRouter

from core.ai.agent import Agent
from models.chat import ChatRequest, ChatResponse
from utils.config import Config

router = APIRouter(tags=["Chat"])


@router.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest) -> ChatResponse:
    """Answer the latest user message, searching only the session's documents.

    A plain `def`, so FastAPI runs it in its thread pool and the model calls
    do not block the event loop.

    Args:
        request: Chat session and the conversation so far, ending with the
            user's new message.

    Returns:
        The assistant's reply.
    """
    agent = Agent(request.session_id, Config.model_id)
    reply = agent.invoke([message.model_dump() for message in request.messages])
    return ChatResponse(reply=reply)
