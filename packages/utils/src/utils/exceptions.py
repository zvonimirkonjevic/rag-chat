from loguru import logger


class AppException(Exception):
    """Base for application errors that carry a machine-readable type.

    Args:
        message: Human-readable description of the error.
        error_type: Stable identifier clients can match on.
    """
    def __init__(self, message: str, error_type: str = "AppException"):
        self.message = message
        self.error_type = error_type
        super().__init__(self.message)

    def to_dict(self):
        """Serialize the exception details to a dictionary."""
        return {"error_type": self.error_type, "message": self.message}


class DatabaseError(AppException):
    """The database is unavailable or used before initialization."""

    def __init__(self, message: str):
        super().__init__(message, error_type="DatabaseError")


class SessionDeletedError(AppException):
    """The chat session was soft-deleted, so its id cannot be reused."""

    def __init__(self, session_id: str):
        super().__init__(
            f"session deleted: session_id={session_id}",
            error_type="SessionDeletedError",
        )


class FileTooLargeError(AppException):
    """The file exceeds the size limit."""

    def __init__(self, size_bytes: int, max_bytes: int):
        super().__init__(
            f"file too large: size_bytes={size_bytes}, max_bytes={max_bytes}",
            error_type="FileTooLargeError",
        )


class DocumentNotFoundError(AppException):
    """The document does not exist, was deleted or belongs to another session."""

    def __init__(self, document_id: str):
        super().__init__(
            f"document not found: document_id={document_id}",
            error_type="DocumentNotFoundError",
        )


class TooManyFilesError(AppException):
    """The request carries more files than allowed."""

    def __init__(self, count: int, max_files: int):
        super().__init__(
            f"too many files: count={count}, max_files={max_files}",
            error_type="TooManyFilesError",
        )


class EmptyDocumentError(AppException):
    """No text could be extracted from the file, e.g. a scanned PDF."""

    def __init__(self, filename: str):
        super().__init__(
            f"no text extracted: filename={filename!r}",
            error_type="EmptyDocumentError",
        )


class UnsupportedFileTypeError(AppException):
    """The file's type is unknown or has no processor."""

    def __init__(self, mime_type: str | None, allowed: set[str]):
        super().__init__(
            f"unsupported file type: mime_type={mime_type!r}, allowed={sorted(allowed)}",
            error_type="UnsupportedFileTypeError",
        )
