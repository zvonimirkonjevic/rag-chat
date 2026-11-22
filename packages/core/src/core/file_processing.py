"""Turn an uploaded file into a stored, searchable document."""
import time
import uuid

from langchain_text_splitters import RecursiveCharacterTextSplitter
from loguru import logger
from openai import OpenAI
from sqlalchemy.orm import Session

from core import crud
from core.ocr.base import OCRProcessor
from utils.exceptions import (
    AppException,
    EmptyDocumentError,
    FileTooLargeError,
    UnsupportedFileTypeError,
)

# The API accepts up to 2048 inputs per request; 100 chunks of ~1000 chars stay
# far below its per-request token limit too.
EMBEDDING_BATCH_SIZE = 100

# Detected from leading bytes because extensions and client-sent content types can lie.
_MAGIC_BYTES = {
    b"%PDF": "application/pdf",
    b"\x89PNG\r\n\x1a\n": "image/png",
    b"\xff\xd8\xff": "image/jpeg",
}


def detect_mime_type(data: bytes) -> str | None:
    """Identify a file's type from its leading bytes.

    Args:
        data: Raw bytes of the file.

    Returns:
        The MIME type, or None if the format is not recognised.
    """
    for magic, mime_type in _MAGIC_BYTES.items():
        if data.startswith(magic):
            return mime_type
    return None


def validate_file(data: bytes, max_bytes: int, allowed: set[str]) -> str:
    """Check a file against the size limit and the allowed types.

    Args:
        data: Raw bytes of the file.
        max_bytes: Largest accepted file size.
        allowed: MIME types that can be processed.

    Returns:
        The file's detected MIME type.

    Raises:
        FileTooLargeError: The file is larger than `max_bytes`.
        UnsupportedFileTypeError: The type is unrecognised or not in `allowed`.
    """
    if len(data) > max_bytes:
        raise FileTooLargeError(len(data), max_bytes)
    mime_type = detect_mime_type(data)
    if mime_type not in allowed:
        raise UnsupportedFileTypeError(mime_type, allowed)
    return mime_type


def chunk_text(text: str) -> list[str]:
    """Split text into overlapping chunks sized for embedding.

    Args:
        text: Full text extracted from a document.

    Returns:
        Chunks of at most 1000 characters, split on paragraph, line and word
        boundaries where possible.
    """
    splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=200)
    return splitter.split_text(text)


def embed_chunks(chunks: list[str], client: OpenAI | None = None) -> list[list[float]]:
    """Embed chunks with OpenAI, batching requests.

    Args:
        chunks: Texts to embed.
        client: OpenAI client to use; defaults to one configured from the
            `OPENAI_API_KEY` environment variable.

    Returns:
        One embedding per chunk, in the same order.
    """
    client = client or OpenAI()
    embeddings: list[list[float]] = []
    for start in range(0, len(chunks), EMBEDDING_BATCH_SIZE):
        response = client.embeddings.create(
            model="text-embedding-3-large", input=chunks[start : start + EMBEDDING_BATCH_SIZE]
        )
        embeddings.extend(item.embedding for item in response.data)
    return embeddings


def process_file(
    db: Session,
    *,
    session_id: uuid.UUID,
    filename: str,
    data: bytes,
    processors: dict[str, OCRProcessor],
    max_bytes: int,
    client: OpenAI | None = None,
) -> uuid.UUID:
    """Extract, chunk and embed one uploaded file, then store it in a session.

    The file stays in memory as bytes; nothing is written to disk. Cheap checks
    (size, type, session) run before the costly text extraction and embedding.
    The function only flushes, so the caller's transaction decides whether the
    document is kept (e.g. rolled back together with the other files of a
    failed upload).

    Args:
        db: Open database session; the caller commits.
        session_id: Chat session the document belongs to, created on first use.
        filename: Original filename as uploaded.
        data: Raw bytes of the file.
        processors: OCR processor per supported MIME type; its keys are the
            accepted types.
        max_bytes: Largest accepted file size.
        client: OpenAI client for embeddings; see `embed_chunks`.

    Returns:
        Id of the stored document.

    Raises:
        FileTooLargeError: The file is larger than `max_bytes`.
        UnsupportedFileTypeError: The file's type has no processor.
        EmptyDocumentError: No text could be extracted from the file.
        SessionDeletedError: The session was soft-deleted.
    """
    started = time.perf_counter()
    logger.info(
        f"processing file: filename={filename!r}, session_id={session_id}, size_bytes={len(data)}"
    )
    try:
        mime_type = validate_file(data, max_bytes, set(processors))
        # Checked before extraction so a deleted session is not billed for embeddings.
        crud.get_or_create_chat_session(db, session_id)
        text = processors[mime_type].extract_text(data, mime_type)
        # Whitespace-only text would produce no chunks, leaving a document no
        # search can ever find.
        if not text.strip():
            raise EmptyDocumentError(filename)

        chunks = chunk_text(text)
        embeddings = embed_chunks(chunks, client)

        document = crud.create_document(
            db,
            session_id=session_id,
            filename=filename,
            mime_type=mime_type,
            size_bytes=len(data),
            text=text,
        )
        crud.create_chunks(db, document.id, chunks, embeddings)
    except AppException as e:
        # Expected rejections (bad file, deleted session): no traceback needed.
        logger.warning(
            f"file rejected: filename={filename!r}, session_id={session_id}, "
            f"error_type={e.error_type}, message={e.message!r}"
        )
        raise
    except Exception:
        logger.exception(f"file processing failed: filename={filename!r}, session_id={session_id}")
        raise

    logger.info(
        f"file processed: filename={filename!r}, document_id={document.id}, "
        f"chunks={len(chunks)}, duration_ms={(time.perf_counter() - started) * 1000:.0f}"
    )
    return document.id
