"""OCR processor that recognises text in images with EasyOCR."""
import io

import easyocr
from PIL import Image

from core.ocr.base import OCRProcessor
from utils.exceptions import UnsupportedFileTypeError

IMAGE_MIME_TYPES = {"image/png", "image/jpeg"}


class EasyOCRProcessor(OCRProcessor):
    """Extracts text from PNG and JPEG images on the CPU.

    Loading the models takes seconds and hundreds of MB of memory, so create
    one instance and reuse it. The models are downloaded to `~/.EasyOCR` on
    first use.

    Args:
        languages: EasyOCR language codes to recognise.
        max_side: Longest image side, in pixels, that is passed to OCR.
    """

    def __init__(self, languages: tuple[str, ...] = ("en",), max_side: int = 2000):
        self.max_side = max_side
        self._reader = easyocr.Reader(list(languages), gpu=False, verbose=False)

    def extract_text(self, data: bytes, mime_type: str) -> str:
        if mime_type not in IMAGE_MIME_TYPES:
            raise UnsupportedFileTypeError(mime_type, IMAGE_MIME_TYPES)

        image = Image.open(io.BytesIO(data))
        # Phone photos are ~12 MP; OCR time grows with pixel count, and a
        # 3024x4032 receipt took 164s at full size but 21s at 2000px with the
        # same result.
        if max(image.size) > self.max_side:
            image.thumbnail((self.max_side, self.max_side))
            buffer = io.BytesIO()
            image.convert("RGB").save(buffer, format="PNG")
            data = buffer.getvalue()

        # paragraph=True merges nearby boxes into lines in reading order.
        return "\n".join(self._reader.readtext(data, detail=0, paragraph=True))
