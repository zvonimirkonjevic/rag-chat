"""Database operations for chat sessions, documents and chunks.

Every function takes an open `Session` and only flushes, never commits, so the
caller owns the transaction and can group several operations into one commit
(e.g. all files of a single upload). Deletes are soft: they set `deleted_at`,
and every read skips rows where it is set.
"""
import uuid

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from core.database.database_models import ChatSession, Chunk, Document
from utils.exceptions import SessionDeletedError


# Sessions


def get_chat_session(db: Session, session_id: uuid.UUID) -> ChatSession | None:
    """Get an active chat session.

    Args:
        db: Open database session.
        session_id: Id of the chat session.

    Returns:
        The session, or None if it does not exist or was deleted.
    """
    return db.scalar(
        select(ChatSession).where(ChatSession.id == session_id, ChatSession.deleted_at.is_(None))
    )


def get_or_create_chat_session(db: Session, session_id: uuid.UUID) -> ChatSession:
    """Get an active chat session, creating it on first use.

    The client generates session ids, so the first upload of a session is what
    creates its row.

    Args:
        db: Open database session.
        session_id: Id of the chat session.

    Returns:
        The existing or newly created session.

    Raises:
        SessionDeletedError: If the session was soft-deleted. Its row still
            exists, so the id cannot be created again.
    """
    chat_session = db.get(ChatSession, session_id)
    if chat_session is None:
        chat_session = ChatSession(id=session_id)
        db.add(chat_session)
        db.flush()
    elif chat_session.deleted_at is not None:
        raise SessionDeletedError(str(session_id))
    return chat_session


def soft_delete_chat_session(db: Session, session_id: uuid.UUID) -> bool:
    """Soft-delete a chat session together with its documents and chunks.

    `ON DELETE CASCADE` only fires on a real DELETE, so the children are marked
    here explicitly. `now()` is fixed for the whole transaction, so all three
    tables get the same timestamp.

    Args:
        db: Open database session.
        session_id: Id of the chat session.

    Returns:
        True if an active session was deleted, False if none was found.
    """
    result = db.execute(
        update(ChatSession)
        .where(ChatSession.id == session_id, ChatSession.deleted_at.is_(None))
        .values(deleted_at=func.now())
    )
    if result.rowcount == 0:
        return False

    session_documents = select(Document.id).where(Document.session_id == session_id)
    db.execute(
        update(Chunk)
        .where(Chunk.document_id.in_(session_documents), Chunk.deleted_at.is_(None))
        .values(deleted_at=func.now())
    )
    db.execute(
        update(Document)
        .where(Document.session_id == session_id, Document.deleted_at.is_(None))
        .values(deleted_at=func.now())
    )
    return True


# Documents


def create_document(
    db: Session,
    *,
    session_id: uuid.UUID,
    filename: str,
    mime_type: str,
    size_bytes: int,
    text: str,
) -> Document:
    """Store a document's extracted text.

    Args:
        db: Open database session.
        session_id: Id of the owning chat session, which must already exist.
        filename: Original filename as uploaded.
        mime_type: Type detected from the file's content.
        size_bytes: Size of the uploaded file.
        text: Full text extracted from the file.

    Returns:
        The new document, flushed so its id is set.
    """
    document = Document(
        session_id=session_id,
        filename=filename,
        mime_type=mime_type,
        size_bytes=size_bytes,
        text=text,
    )
    db.add(document)
    db.flush()
    return document


def get_document(db: Session, document_id: uuid.UUID) -> Document | None:
    """Get an active document.

    Args:
        db: Open database session.
        document_id: Id of the document.

    Returns:
        The document, or None if it does not exist or was deleted.
    """
    return db.scalar(
        select(Document).where(Document.id == document_id, Document.deleted_at.is_(None))
    )


def list_documents(db: Session, session_id: uuid.UUID) -> list[Document]:
    """List a chat session's active documents, oldest first.

    Args:
        db: Open database session.
        session_id: Id of the chat session.

    Returns:
        The session's documents; empty if it has none.
    """
    return list(
        db.scalars(
            select(Document)
            .where(Document.session_id == session_id, Document.deleted_at.is_(None))
            .order_by(Document.created_at)
        )
    )


def soft_delete_document(db: Session, document_id: uuid.UUID) -> bool:
    """Soft-delete a document together with its chunks.

    Args:
        db: Open database session.
        document_id: Id of the document.

    Returns:
        True if an active document was deleted, False if none was found.
    """
    result = db.execute(
        update(Document)
        .where(Document.id == document_id, Document.deleted_at.is_(None))
        .values(deleted_at=func.now())
    )
    if result.rowcount == 0:
        return False

    db.execute(
        update(Chunk)
        .where(Chunk.document_id == document_id, Chunk.deleted_at.is_(None))
        .values(deleted_at=func.now())
    )
    return True


# Chunks


def create_chunks(
    db: Session,
    document_id: uuid.UUID,
    contents: list[str],
    embeddings: list[list[float]],
) -> list[Chunk]:
    """Store a document's chunks with their embeddings.

    Args:
        db: Open database session.
        document_id: Id of the owning document.
        contents: Chunk texts, in document order.
        embeddings: One embedding per chunk, in the same order.

    Returns:
        The new chunks, flushed so their ids are set.

    Raises:
        ValueError: If `contents` and `embeddings` differ in length, which
            would silently pair chunks with the wrong vectors.
    """
    if len(contents) != len(embeddings):
        raise ValueError(
            f"chunk/embedding count mismatch: contents={len(contents)}, embeddings={len(embeddings)}"
        )
    chunks = [
        Chunk(document_id=document_id, chunk_index=index, content=content, embedding=embedding)
        for index, (content, embedding) in enumerate(zip(contents, embeddings))
    ]
    db.add_all(chunks)
    db.flush()
    return chunks


def search_chunks(
    db: Session,
    session_id: uuid.UUID,
    query_embedding: list[float],
    limit: int = 5,
) -> list[Chunk]:
    """Find a chat session's chunks closest to a query embedding.

    Uses cosine distance, which OpenAI recommends for its embeddings. There is
    no vector index, so this is an exact scan over the session's chunks.

    Args:
        db: Open database session.
        session_id: Id of the chat session to search in.
        query_embedding: Embedding of the user's question.
        limit: Maximum number of chunks to return.

    Returns:
        The closest active chunks, most similar first.
    """
    return list(
        db.scalars(
            select(Chunk)
            .join(Document)
            .where(
                Document.session_id == session_id,
                Document.deleted_at.is_(None),
                Chunk.deleted_at.is_(None),
            )
            .order_by(Chunk.embedding.cosine_distance(query_embedding))
            .limit(limit)
        )
    )
