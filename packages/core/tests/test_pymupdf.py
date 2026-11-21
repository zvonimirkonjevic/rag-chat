"""Tests for the PyMuPDF text-layer processor."""
from pathlib import Path

import pytest

from core.ocr.pymupdf import PyMuPDFProcessor
from utils.exceptions import UnsupportedFileTypeError

INVOICE_PATH = Path(__file__).resolve().parents[3] / "data" / "invoice_Aaron Bergman_36258.pdf"


def test_extracts_text_from_digital_pdf():
    text = PyMuPDFProcessor().extract_text(INVOICE_PATH.read_bytes(), "application/pdf")

    assert "36258" in text


def test_rejects_non_pdf_mime_type():
    with pytest.raises(UnsupportedFileTypeError, match="mime_type='image/png'"):
        PyMuPDFProcessor().extract_text(b"\x89PNG", "image/png")
