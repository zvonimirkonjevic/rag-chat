"""Request and response models of the document endpoints."""
import uuid
from datetime import datetime

from fastapi import UploadFile
from pydantic import BaseModel, ConfigDict


class ProcessRequest(BaseModel):
    """Multipart form of `POST /process`."""

    session_id: uuid.UUID
    files: list[UploadFile]


class DocumentsRequest(BaseModel):
    """Query string of the `/documents` endpoints; documents are only visible to their session."""

    session_id: uuid.UUID


class ProcessResponse(BaseModel):
    document_ids: list[uuid.UUID]


class DocumentResponse(BaseModel):
    """A document's metadata, without its text."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    filename: str
    mime_type: str
    size_bytes: int
    created_at: datetime


class DocumentDetailResponse(DocumentResponse):
    text: str
