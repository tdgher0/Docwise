import re
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from starlette.concurrency import run_in_threadpool

from ..services import documents, vector_store, workspaces
from ..settings import settings

router = APIRouter()


@router.post("/documents/upload", status_code=201, tags=["documents"])
async def upload_document(
    file: UploadFile = File(...),
    workspace: workspaces.TemporaryWorkspace | None = Depends(workspaces.require_workspace),
) -> dict[str, str | int]:
    """Extract, chunk, and index one supported document."""
    if settings.demo_read_only:
        raise HTTPException(status_code=403, detail="Document uploads are disabled in this public demo.")
    filename = documents.safe_filename(file.filename)
    content = await file.read(settings.max_upload_bytes + 1)
    if len(content) > settings.max_upload_bytes:
        raise HTTPException(status_code=413, detail=f"File is larger than the {settings.max_upload_bytes // (1024 * 1024)} MB per-file limit.")
    if not content:
        raise HTTPException(status_code=422, detail="The uploaded document is empty.")
    return await run_in_threadpool(documents.index_document, filename, content, workspace)


@router.get("/documents", tags=["documents"])
def list_documents(workspace: workspaces.TemporaryWorkspace | None = Depends(workspaces.require_workspace)) -> list[dict[str, str | int]]:
    collection = vector_store.get_collection()
    records = collection.get(where=workspaces.workspace_filter(workspace), include=["metadatas"]) if workspace else collection.get(include=["metadatas"])
    documents: dict[str, dict[str, str | int]] = {}
    for metadata in records.get("metadatas") or []:
        if not metadata:
            continue
        source_id = str(metadata["source_id"])
        current = documents.setdefault(source_id, {"source_id": source_id, "filename": str(metadata["filename"]), "chunks": 0})
        current["chunks"] = int(current["chunks"]) + 1
    return sorted(documents.values(), key=lambda item: str(item["filename"]).lower())


@router.delete("/documents/{source_id}", tags=["documents"])
def delete_document(source_id: str, workspace: workspaces.TemporaryWorkspace | None = Depends(workspaces.require_workspace)) -> dict[str, str]:
    if settings.demo_read_only:
        raise HTTPException(status_code=403, detail="Document deletion is disabled in this public demo.")
    # Uploaded document IDs are SHA-256 hex digests. Validate before using the
    # value in a filesystem path so a crafted ID cannot escape the upload dir.
    if not re.fullmatch(r"[a-f0-9]{64}", source_id):
        raise HTTPException(status_code=422, detail="Invalid document identifier.")
    collection = vector_store.get_collection()
    condition = {"source_id": source_id}
    if workspace:
        condition = {"$and": [condition, {"workspace_id": workspace.workspace_id}]}
    collection.delete(where=condition)
    upload_dir = workspaces._workspace_upload_dir(workspace.workspace_id) if workspace else Path(settings.uploads_path)
    (upload_dir / source_id).unlink(missing_ok=True)
    return {"source_id": source_id, "status": "deleted"}
