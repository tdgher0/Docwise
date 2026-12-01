import zipfile
from io import BytesIO
from pathlib import Path

from docx import Document as WordDocument
from fastapi import HTTPException
from pypdf import PdfReader

from ..settings import settings


def split_text(text: str) -> list[str]:
    """Split text into overlapping character windows, preferring nearby spaces."""
    clean = " ".join(text.split())
    if not clean:
        return []

    chunks: list[str] = []
    start = 0
    while start < len(clean):
        end = min(start + settings.chunk_size, len(clean))
        if end < len(clean):
            boundary = clean.rfind(" ", start + settings.chunk_size // 2, end)
            if boundary > start:
                end = boundary
        chunk = clean[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end >= len(clean):
            break
        start = max(end - settings.chunk_overlap, start + 1)
    return chunks


def extract_pages(filename: str, content: bytes) -> list[tuple[str, int | None]]:
    extension = Path(filename).suffix.lower()
    if extension in {".txt", ".md", ".markdown"}:
        return [(content.decode("utf-8-sig"), None)]
    if extension == ".pdf":
        reader = PdfReader(BytesIO(content), strict=False)
        if len(reader.pages) > settings.max_document_pages:
            raise HTTPException(status_code=413, detail=f"Documents are limited to {settings.max_document_pages} pages.")
        pages = [(page.extract_text() or "", page_number) for page_number, page in enumerate(reader.pages, start=1)]
        if not any(text.strip() for text, _ in pages):
            raise HTTPException(status_code=422, detail="This PDF has no selectable text. Scanned PDFs need OCR, which is not supported yet.")
        return pages
    if extension == ".docx":
        document = WordDocument(BytesIO(content))
        lines = [paragraph.text for paragraph in document.paragraphs if paragraph.text.strip()]
        for table in document.tables:
            for row in table.rows:
                lines.append(" | ".join(cell.text.strip() for cell in row.cells if cell.text.strip()))
        return [("\n".join(lines), None)]
    raise HTTPException(status_code=415, detail="Supported formats are PDF, DOCX, TXT, and Markdown (.md).")


def validate_document_content(filename: str, content: bytes) -> None:
    extension = Path(filename).suffix.lower()
    if extension not in {".pdf", ".docx", ".txt", ".md"}:
        raise HTTPException(status_code=415, detail="Supported document types are PDF, DOCX, TXT, and Markdown (.md).")
    if extension == ".pdf" and b"%PDF-" not in content[:1024]:
        raise HTTPException(status_code=415, detail="The file content does not look like a valid PDF.")
    if extension in {".txt", ".md"}:
        try:
            content.decode("utf-8-sig")
        except UnicodeDecodeError as error:
            raise HTTPException(status_code=422, detail="Text documents must use UTF-8 encoding.") from error
    if extension == ".docx":
        try:
            with zipfile.ZipFile(BytesIO(content)) as archive:
                expanded_bytes = sum(item.file_size for item in archive.infolist())
                if "word/document.xml" not in archive.namelist() or expanded_bytes > settings.max_upload_bytes * 10:
                    raise HTTPException(status_code=422, detail="The Word document is invalid or expands beyond the safe processing limit.")
        except zipfile.BadZipFile as error:
            raise HTTPException(status_code=415, detail="The file content does not look like a valid DOCX document.") from error


def safe_filename(filename: str | None) -> str:
    name = Path((filename or "document.txt").replace("\\", "/")).name
    return "".join(char for char in name if char.isalnum() or char in " ._-()").strip()[:180] or "document.txt"
