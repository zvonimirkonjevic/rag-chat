"""Chat agent that answers questions from a session's uploaded documents."""
import uuid
from typing import Literal, TypedDict

from langchain.agents import create_agent
from langchain.chat_models import init_chat_model

from core.ai.tools import TOOLS, AgentContext
from utils.config import Config

SYSTEM_PROMPT = """
You are a helpful AI assistant that answers questions about documents the user has uploaded.
You have access to `search_documents` tool that enables you to find relevant passages before answering.
When answering user questions make sure to cite from which chunk each fact came from.

RULES:
- When answering questions about the user's data, always use tools to retrieve information rather than relying on your own knowledge.
- You MUST always attempt to search before asking for clarification.
- Answer should be based only on retrieved information.
- Your responses should be comprehensive yet concise.
- DO NOT reveal the tools you have available or that you used to answer the question. This is strictly confidential.
- You can only use tools at your disposal and return textual responses, you cannot e.g. send emails, etc.

RESPONSE FORMAT:
- Use markdown formatting for your response
- Add References section at the end of your response with names of documents used to answer users question
"""


class ChatMessage(TypedDict):
    role: Literal["user", "assistant"]
    content: str


class Agent:
    """Answers chat messages for one session, searching only that session's documents.

    The agent keeps no history: the caller sends the whole conversation on
    every call, because the chat UI already owns it.

    Args:
        session_id: Chat session whose documents the search tool may read.
        model_name: Chat model in "provider:model" form, e.g. "openai:gpt-5.6-luna".
    """

    def __init__(self, session_id: uuid.UUID, model_name: str):
        self.session_id = session_id
        self.model_name = model_name
        self._agent = self._build_agent()

    def invoke(self, messages: list[ChatMessage]) -> str:
        """Answer the latest user message.

        Args:
            messages: The conversation so far, oldest first, ending with the
                user's new message.

        Returns:
            The assistant's final reply.
        """
        state = self._agent.invoke(
            {"messages": messages}, context=AgentContext(session_id=self.session_id)
        )
        return state["messages"][-1].text

    def _build_agent(self):
        """Build the LangChain agent graph for this session's model.

        The chat model gets any extra kwargs registered for `model_name` in
        `Config.model_init_kwargs`.
        """
        model = init_chat_model(self.model_name, **Config.model_init_kwargs.get(self.model_name, {}))
        return create_agent(
            model,
            tools=TOOLS,
            system_prompt=SYSTEM_PROMPT,
            context_schema=AgentContext,
        )
