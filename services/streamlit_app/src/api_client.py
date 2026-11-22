"""Requests to the RAG chat API's document and chat endpoints."""
import os
from typing import TypedDict

import httpx
from streamlit.runtime.uploaded_file_manager import UploadedFile


class DocumentSummary(TypedDict):
    id: str
    filename: str
    mime_type: str
    size_bytes: int
    created_at: str
    """ISO 8601 timestamp."""


class DocumentDetail(DocumentSummary):
    text: str


class ApiError(Exception):
    """The API is unreachable or rejected a request; the message is safe to show to the user."""


def _request(method: str, path: str, timeout: float = 10, **kwargs) -> httpx.Response:
    """Send a request to the API, turning every failure into an `ApiError`.

    The API URL is read from `API_URL`, defaulting to a locally running API.

    Raises:
        ApiError: The API is unreachable, too slow or returned an error.
    """
    api_url = os.getenv("API_URL", "http://localhost:8000")
    try:
        response = httpx.request(method, f"{api_url}{path}", timeout=timeout, **kwargs)
    except httpx.TimeoutException as e:
        # A crashed app behind uvicorn's reloader still accepts connections but never replies.
        raise ApiError(f"API did not respond within {timeout:.0f}s") from e
    except httpx.HTTPError as e:
        raise ApiError(f"API unreachable: {e}") from e

    if response.is_error:
        try:
            message = response.json()["message"]
        except (ValueError, KeyError):
            message = f"status={response.status_code}"
        raise ApiError(message)
    return response


def chat(session_id: str, messages: list[dict[str, str]]) -> str:
    """Answer the latest user message from the session's documents."""
    response = _request(
        "POST",
        "/chat",
        json={"session_id": session_id, "messages": messages},
        # The agent may search documents and reason over them before replying.
        timeout=120,
    )
    return response.json()["reply"]


def upload_documents(session_id: str, files: list[UploadedFile]) -> None:
    """Extract, embed and store files for a chat session."""
    _request(
        "POST",
        "/process",
        data={"session_id": session_id},
        files=[("files", (file.name, file.getvalue(), file.type)) for file in files],
        # OCR and embedding run before /process responds, which takes a while for long PDFs.
        timeout=300,
    )


def list_documents(session_id: str) -> list[DocumentSummary]:
    """List a chat session's documents, oldest first."""
    return _request("GET", "/documents", params={"session_id": session_id}).json()


def get_document(session_id: str, document_id: str) -> DocumentDetail:
    """Get a document with its extracted text."""
    return _request("GET", f"/documents/{document_id}", params={"session_id": session_id}).json()


def delete_document(session_id: str, document_id: str) -> None:
    """Delete a document so the chat no longer uses it."""
    _request("DELETE", f"/documents/{document_id}", params={"session_id": session_id})
