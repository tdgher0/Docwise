from hashlib import sha256
from pathlib import Path
from threading import RLock

from fastapi import HTTPException

from ..settings import settings
from .document_parsing import extract_pages, safe_filename, split_text, validate_document_content
from . import vector_store, workspaces

API_DIR = Path(__file__).resolve().parents[2]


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
