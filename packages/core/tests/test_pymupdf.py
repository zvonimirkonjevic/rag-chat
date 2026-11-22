"""Tests for the PDF processor and its EasyOCR fallback for scanned pages."""
from pathlib import Path

import pymupdf
import pytest

from core.ocr.easyocr import EasyOCRProcessor
from core.ocr.pymupdf import PyMuPDFProcessor
from utils.exceptions import UnsupportedFileTypeError

INVOICE_PATH = Path(__file__).resolve().parents[3] / "data" / "invoice_Aaron Bergman_36258.pdf"


def _scanned_pdf(text: str) -> bytes:
    """Build a one-page PDF whose only content is an image of `text`, like a scan."""
    with pymupdf.open() as source:
        page = source.new_page(width=400, height=120)
        page.insert_text((20, 70), text, fontsize=28)
        image = page.get_pixmap(dpi=150).tobytes("png")
    with pymupdf.open() as scan:
        scan.new_page(width=400, height=120).insert_image(pymupdf.Rect(0, 0, 400, 120), stream=image)
        return scan.tobytes()


def test_extracts_text_from_digital_pdf():
    text = PyMuPDFProcessor().extract_text(INVOICE_PATH.read_bytes(), "application/pdf")

    assert "36258" in text


def test_ocrs_scanned_pages_with_easyocr():
    scan = _scanned_pdf("Invoice 36258")
    assert PyMuPDFProcessor().extract_text(scan, "application/pdf").strip() == ""

    text = PyMuPDFProcessor(image_ocr=EasyOCRProcessor()).extract_text(scan, "application/pdf")

    assert "36258" in text


def test_rejects_non_pdf_mime_type():
    with pytest.raises(UnsupportedFileTypeError, match="mime_type='image/png'"):
        PyMuPDFProcessor().extract_text(b"\x89PNG", "image/png")
