"""Document endpoints: upload, list, view and delete."""
import uuid
from functools import cache
from typing import Annotated

from fastapi import APIRouter, File, Query, Response

from core import crud
from core.database.client import session_scope
from core.file_processing import process_file, validate_file
from core.ocr.base import OCRProcessor
from core.ocr.easyocr import EasyOCRProcessor
from core.ocr.pymupdf import PyMuPDFProcessor
from models.files import (
    DocumentDetailResponse,
    DocumentResponse,
    DocumentsRequest,
    ProcessRequest,
    ProcessResponse,
)
from utils.exceptions import DocumentNotFoundError, TooManyFilesError

MAX_FILE_BYTES = 20 * 1024 * 1024
MAX_FILES = 10

router = APIRouter(tags=["Documents"])


@cache
def get_processors() -> dict[str, OCRProcessor]:
    """Map each accepted MIME type to its processor, built on first use.

    Cached because loading EasyOCR's models takes seconds and hundreds of MB,
    so one instance serves every request.
    """
    easyocr = EasyOCRProcessor()
    return {
        "application/pdf": PyMuPDFProcessor(image_ocr=easyocr),
        "image/png": easyocr,
        "image/jpeg": easyocr,
    }


@router.post("/process", response_model=ProcessResponse)
# File() rather than Form(): both parse the model from form fields, but only File()
# documents the body as multipart, so /docs offers a file picker.
def process(request: Annotated[ProcessRequest, File()]) -> ProcessResponse:
    """Extract, embed and store documents for a chat session.

    A plain `def`, so FastAPI runs it in its thread pool and the CPU-bound OCR
    does not block the event loop. All files are validated before any OCR runs
    and stored in one transaction, so a bad file fails the whole request.

    Args:
        request: Chat session the documents belong to and the uploaded PDF,
            PNG or JPEG files.

    Returns:
        Ids of the stored documents, in upload order.

    Raises:
        TooManyFilesError: More than `MAX_FILES` files were sent.
    """
    if len(request.files) > MAX_FILES:
        raise TooManyFilesError(len(request.files), MAX_FILES)

    processors = get_processors()
    # Reading one byte past the limit detects an oversized file without loading
    # all of it into memory.
    uploads = [(file.filename or "upload", file.file.read(MAX_FILE_BYTES + 1)) for file in request.files]
    for _, data in uploads:
        validate_file(data, MAX_FILE_BYTES, set(processors))

    with session_scope() as db:
        document_ids = [
            process_file(
                db,
                session_id=request.session_id,
                filename=filename,
                data=data,
                processors=processors,
                max_bytes=MAX_FILE_BYTES,
            )
            for filename, data in uploads
        ]
    return ProcessResponse(document_ids=document_ids)


@router.get("/documents", response_model=list[DocumentResponse])
def list_documents(request: Annotated[DocumentsRequest, Query()]) -> list[DocumentResponse]:
    """List a chat session's documents, oldest first, without their text.

    Args:
        request: Chat session to list documents for.

    Returns:
        The session's documents; empty if it has none.
    """
    with session_scope() as db:
        documents = crud.list_documents(db, request.session_id)
        return [DocumentResponse.model_validate(d) for d in documents]


@router.get("/documents/{document_id}", response_model=DocumentDetailResponse)
def get_document(
    document_id: uuid.UUID, request: Annotated[DocumentsRequest, Query()]
) -> DocumentDetailResponse:
    """Get a document with its extracted text.

    Args:
        document_id: Id of the document.
        request: Chat session the document must belong to.

    Returns:
        The document's metadata and full extracted text.

    Raises:
        DocumentNotFoundError: The document does not exist, was deleted or
            belongs to another session.
    """
    with session_scope() as db:
        document = crud.get_document(db, document_id)
        # Reported as missing rather than forbidden so ids from other sessions can't be probed.
        if document is None or document.session_id != request.session_id:
            raise DocumentNotFoundError(str(document_id))
        return DocumentDetailResponse.model_validate(document)


@router.delete("/documents/{document_id}", status_code=204)
def delete_document(
    document_id: uuid.UUID, request: Annotated[DocumentsRequest, Query()]
) -> Response:
    """Soft-delete a document and its chunks, so retrieval no longer finds them.

    Args:
        document_id: Id of the document.
        request: Chat session the document must belong to.

    Raises:
        DocumentNotFoundError: The document does not exist, was deleted or
            belongs to another session.
    """
    with session_scope() as db:
        document = crud.get_document(db, document_id)
        # Reported as missing rather than forbidden so ids from other sessions can't be probed.
        if document is None or document.session_id != request.session_id:
            raise DocumentNotFoundError(str(document_id))
        crud.soft_delete_document(db, document_id)
    return Response(status_code=204)
