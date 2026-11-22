"""OCR processor that reads PDFs with PyMuPDF, falling back to image OCR for scanned pages."""
import pymupdf

from core.ocr.base import OCRProcessor
from utils.exceptions import UnsupportedFileTypeError

# High enough for small print to stay legible to OCR, low enough to keep each
# page's OCR in the tens of seconds on a CPU.
SCAN_DPI = 150


class PyMuPDFProcessor(OCRProcessor):
    """Extracts text from PDFs.

    Pages with a text layer are read directly, which is exact and takes
    milliseconds. Pages without one (scans) are rendered to an image and
    passed to `image_ocr`, since recognising characters is far slower and
    less accurate than reading them.

    Args:
        image_ocr: Processor for pages without a text layer; without one,
            those pages yield no text.
    """

    def __init__(self, image_ocr: OCRProcessor | None = None):
        self.image_ocr = image_ocr

    def extract_text(self, data: bytes, mime_type: str) -> str:
        if mime_type != "application/pdf":
            raise UnsupportedFileTypeError(mime_type, {"application/pdf"})
        with pymupdf.open(stream=data, filetype="pdf") as doc:
            return "\n\n".join(self._page_text(page) for page in doc)

    def _page_text(self, page: pymupdf.Page) -> str:
        text = page.get_text()
        if text.strip() or self.image_ocr is None:
            return text
        image = page.get_pixmap(dpi=SCAN_DPI).tobytes("png")
        return self.image_ocr.extract_text(image, "image/png")
