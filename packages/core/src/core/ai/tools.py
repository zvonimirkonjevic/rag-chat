"""Tools the chat agent can call."""
import uuid
from dataclasses import dataclass

from langchain.tools import ToolRuntime, tool

from core import crud
from core.database.client import session_scope
from core.file_processing import embed_chunks


@dataclass
class AgentContext:
    """Per-run values the tools read but the model never sees.

    Passing `session_id` here instead of as a tool argument means the model
    cannot pick, or be prompted into picking, another session's documents.
    """

    session_id: uuid.UUID


@tool(parse_docstring=True)
def search_documents(query: str, runtime: ToolRuntime[AgentContext]) -> str:
    """Search the user's uploaded documents for passages relevant to a query.

    Args:
        query: What to look for, phrased as a standalone question or keywords.
    """
    [query_embedding] = embed_chunks([query])
    with session_scope() as db:
        chunks = crud.search_chunks(db, runtime.context.session_id, query_embedding)
        if not chunks:
            return "No uploaded documents matched the query."
        return "\n\n".join(f"[{chunk.document.filename}]\n{chunk.content}" for chunk in chunks)


TOOLS = [search_documents]
