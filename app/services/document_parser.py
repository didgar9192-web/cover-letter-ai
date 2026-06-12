"""Extract text from PDF and Word resume files."""

from __future__ import annotations

import io
from pathlib import Path

import fitz  # PyMuPDF
from docx import Document


SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".doc"}


def extract_text_from_bytes(content: bytes, filename: str) -> str:
    suffix = Path(filename).suffix.lower()
    if suffix == ".pdf":
        return _extract_pdf(content)
    if suffix in {".docx", ".doc"}:
        return _extract_docx(content)
    raise ValueError(f"Unsupported file type: {suffix}. Use PDF or Word (.docx).")


def extract_text_from_path(path: Path) -> str:
    return extract_text_from_bytes(path.read_bytes(), path.name)


def _extract_pdf(content: bytes) -> str:
    doc = fitz.open(stream=content, filetype="pdf")
    try:
        parts: list[str] = []
        for page in doc:
            text = page.get_text("text")
            if text.strip():
                parts.append(text.strip())
        return "\n\n".join(parts)
    finally:
        doc.close()


def _extract_docx(content: bytes) -> str:
    document = Document(io.BytesIO(content))
    parts: list[str] = []
    for paragraph in document.paragraphs:
        if paragraph.text.strip():
            parts.append(paragraph.text.strip())
    for table in document.tables:
        for row in table.rows:
            row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
            if row_text:
                parts.append(row_text)
    return "\n\n".join(parts)
