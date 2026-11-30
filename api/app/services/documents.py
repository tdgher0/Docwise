import zipfile
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from threading import RLock

from docx import Document as WordDocument
from fastapi import HTTPException
from pypdf import PdfReader

from ..settings import settings
from . import vector_store, workspaces

API_DIR = Path(__file__).resolve().parents[2]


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


def collection_has_documents(collection, workspace: workspaces.TemporaryWorkspace | None = None) -> bool:
    """Check whether an index has any matching records without unsupported filtered counts."""
    where = workspaces.workspace_filter(workspace)
    if where:
        return bool(collection.get(where=where, limit=1).get("ids"))
    return collection.count() > 0


def workspace_usage(collection, workspace: workspaces.TemporaryWorkspace) -> tuple[dict[str, int], int]:
    records = collection.get(where=workspaces.workspace_filter(workspace), include=["metadatas"])
    documents: dict[str, int] = {}
    for metadata in records.get("metadatas") or []:
        if metadata:
            documents[str(metadata["source_id"])] = int(metadata.get("size_bytes", 0))
    return documents, sum(documents.values())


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


def seed_demo_document() -> None:
    """Index only the bundled fictional handbook for a read-only public demo."""
    collection = vector_store.get_collection()
    if collection.count() > 0:
        return
    handbook = API_DIR / "sample_data" / "sample_company_handbook.txt"
    content = handbook.read_bytes()
    chunks_with_pages = [
        (chunk, page_number)
        for text, page_number in extract_pages(handbook.name, content)
        for chunk in split_text(text)
    ]
    if not chunks_with_pages:
        raise RuntimeError("The bundled demo handbook contains no readable text.")
    source_id = sha256(content).hexdigest()
    collection.upsert(
        ids=[f"{source_id}:{index}" for index in range(len(chunks_with_pages))],
        documents=[chunk for chunk, _ in chunks_with_pages],
        embeddings=vector_store.embed_documents([chunk for chunk, _ in chunks_with_pages]),
        metadatas=[
            {"source_id": source_id, "filename": handbook.name, "chunk_index": index}
            for index in range(len(chunks_with_pages))
        ],
    )


def seed_workspace_sample_document(workspace: workspaces.TemporaryWorkspace) -> None:
    """Give local development workspaces a fictional starter document to try."""
    handbook = API_DIR / "sample_data" / "sample_company_handbook.txt"
    content = handbook.read_bytes()
    chunks_with_pages = [
        (chunk, page_number)
        for text, page_number in extract_pages(handbook.name, content)
        for chunk in split_text(text)
    ]
    source_id = sha256(content).hexdigest()
    collection = vector_store.get_collection()
    collection.upsert(
        ids=[f"{workspace.workspace_id}:{source_id}:{index}" for index in range(len(chunks_with_pages))],
        documents=[chunk for chunk, _ in chunks_with_pages],
        embeddings=vector_store.embed_documents([chunk for chunk, _ in chunks_with_pages]),
        metadatas=[
            {
                "source_id": source_id,
                "filename": handbook.name,
                "chunk_index": index,
                "size_bytes": len(content),
                "workspace_id": workspace.workspace_id,
                **({"page_number": page_number} if page_number is not None else {}),
            }
            for index, (_, page_number) in enumerate(chunks_with_pages)
        ],
    )


def safe_filename(filename: str | None) -> str:
    name = Path((filename or "document.txt").replace("\\", "/")).name
    return "".join(char for char in name if char.isalnum() or char in " ._-()").strip()[:180] or "document.txt"


def index_document(
    filename: str,
    content: bytes,
    workspace: workspaces.TemporaryWorkspace | None,
) -> dict[str, str | int]:
    """Parse, embed, and index a document without blocking the API event loop."""
    validate_document_content(filename, content)
    try:
        pages = extract_pages(filename, content)
    except HTTPException:
        raise
    except UnicodeDecodeError as error:
        raise HTTPException(status_code=422, detail="Text files must use UTF-8 encoding.") from error
    except Exception as error:
        raise HTTPException(status_code=422, detail="The file could not be read. Check that it is a valid, text-based document.") from error
    if len(pages) > settings.max_document_pages:
        raise HTTPException(status_code=413, detail=f"Documents are limited to {settings.max_document_pages} pages.")
    if sum(len(text) for text, _ in pages) > settings.max_document_characters:
        raise HTTPException(status_code=413, detail="The document contains too much extractable text to process safely.")
    chunks_with_pages = [(chunk, page_number) for text, page_number in pages for chunk in split_text(text)]
    if not chunks_with_pages:
        raise HTTPException(status_code=422, detail="This file does not contain readable text.")
    if len(chunks_with_pages) > settings.max_document_chunks:
        raise HTTPException(status_code=413, detail=f"Documents are limited to {settings.max_document_chunks} searchable passages.")

    source_id = sha256(content).hexdigest()
    collection = vector_store.get_collection()
    upload_storage = workspaces._workspace_upload_dir(workspace.workspace_id) if workspace else Path(settings.uploads_path)
    upload_storage.mkdir(parents=True, exist_ok=True)
    chunk_prefix = f"{workspace.workspace_id}:" if workspace else ""
    chunk_ids = [f"{chunk_prefix}{source_id}:{index}" for index in range(len(chunks_with_pages))]
    chunk_texts = [chunk for chunk, _ in chunks_with_pages]
    chunk_metadatas = [{"source_id": source_id, "filename": filename, "chunk_index": index, "size_bytes": len(content),
                        **({"workspace_id": workspace.workspace_id} if workspace else {}),
                        **({"page_number": page_number} if page_number is not None else {})}
                       for index, (_, page_number) in enumerate(chunks_with_pages)]
    embeddings = vector_store.embed_documents(chunk_texts)
    stored_file = upload_storage / source_id
    workspace_lock = workspace.lock if workspace else RLock()
    with workspace_lock:
        if workspace:
            stored_documents, stored_bytes = workspace_usage(collection, workspace)
            is_new = source_id not in stored_documents
            if is_new and len(stored_documents) >= settings.max_documents_per_workspace:
                raise HTTPException(status_code=413, detail=f"This workspace allows up to {settings.max_documents_per_workspace} documents.")
            if is_new and stored_bytes + len(content) > settings.max_workspace_storage_bytes:
                raise HTTPException(status_code=413, detail="This workspace has reached its total storage limit.")
        stored_file.write_bytes(content)
        try:
            collection.upsert(ids=chunk_ids, documents=chunk_texts, metadatas=chunk_metadatas, embeddings=embeddings)
        except Exception:
            stored_file.unlink(missing_ok=True)
            raise
    return {"source_id": source_id, "filename": filename, "chunks_indexed": len(chunks_with_pages)}
