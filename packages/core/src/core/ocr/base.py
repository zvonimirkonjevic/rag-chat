"""Common interface that every OCR backend implements."""
from abc import ABC, abstractmethod


class OCRProcessor(ABC):
    """Extracts text from a document, independent of the OCR library behind it."""

    @abstractmethod
    def extract_text(self, data: bytes, mime_type: str) -> str:
        """Extract all readable text from a document held in memory.

        Args:
            data: Raw bytes of the document.
            mime_type: The document's type, e.g. `application/pdf` or `image/png`,
                for libraries that cannot detect it from the bytes alone.

        Returns:
            The document's text, pages joined in reading order.
        """
