"""Upload validation: size limits and file-type detection from content."""
from utils.exceptions import FileTooLargeError, UnsupportedFileTypeError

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
