"""Extract English text PDFs; scanned/encrypted PDFs need a separate adapter."""

from io import BytesIO
import re
from .models import Document


def read_pdf(name: str, content: bytes) -> Document:
    from pypdf import PdfReader
    if len(content) > 20 * 1024 * 1024:
        raise ValueError("PDF exceeds the 20 MB demo limit")
    reader = PdfReader(BytesIO(content))
    if reader.is_encrypted:
        raise ValueError("Encrypted PDFs are outside this demo")
    if len(reader.pages) > 100:
        raise ValueError("Use a PDF with at most 100 pages for this small demo")
    text, pages = "", []
    for number, page in enumerate(reader.pages, 1):
        # Preserve layout blank lines, unwrap lines inside each paragraph.
        # Offsets refer to this canonical text, never PDF bytes or geometry.
        raw = page.extract_text(extraction_mode="layout") or ""
        paragraphs = [" ".join(part.split()) for part in re.split(r"\n\s*\n", raw)]
        extracted = "\n\n".join(part for part in paragraphs if part)
        start = len(text)
        text += extracted + "\n\n"
        pages.append((number, start, len(text)))
    if not text.strip():
        raise ValueError("No extractable text. OCR is not included.")
    if len(text) > 150_000:
        raise ValueError("Extracted text exceeds the 150,000 character demo limit")
    return Document(name, text, tuple(pages))
