"""OCR processor that reads the embedded text layer of PDFs with PyMuPDF."""
import pymupdf

from core.ocr.base import OCRProcessor
from utils.exceptions import UnsupportedFileTypeError


class PyMuPDFProcessor(OCRProcessor):
    """Extracts text from digital PDFs.

    Reads the PDF's text layer rather than recognising characters in an image,
    so it is fast but returns no text for scanned PDFs or images.
    """

    def extract_text(self, data: bytes, mime_type: str) -> str:
        if mime_type != "application/pdf":
            raise UnsupportedFileTypeError(mime_type, {"application/pdf"})
        with pymupdf.open(stream=data, filetype="pdf") as doc:
            return "\n\n".join(page.get_text() for page in doc)
