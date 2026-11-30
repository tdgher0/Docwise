import asyncio
import shutil
from dataclasses import dataclass, field
from hashlib import sha256
from pathlib import Path
from threading import Lock, RLock
from time import monotonic

from fastapi import HTTPException, Request

from ..settings import settings
from . import vector_store


@dataclass
class TemporaryWorkspace:
    workspace_id: str
    token_digest: str
    last_activity: float
    lock: RLock = field(default_factory=RLock)


_workspaces_by_token: dict[str, TemporaryWorkspace] = {}


_workspaces_by_id: dict[str, TemporaryWorkspace] = {}


_workspaces_lock = Lock()


def _workspace_upload_dir(workspace_id: str) -> Path:
    return Path(settings.uploads_path) / "temporary" / workspace_id


def _remove_workspace_data(workspace: TemporaryWorkspace) -> None:
    collection = vector_store.get_collection()
    collection.delete(where={"workspace_id": workspace.workspace_id})
    shutil.rmtree(_workspace_upload_dir(workspace.workspace_id), ignore_errors=True)


def clear_orphaned_workspace_data() -> None:
    """Discard prior process workspaces because their in-memory tokens no longer exist."""
    collection = vector_store.get_collection()
    records = collection.get(include=["metadatas"])
    workspace_ids = {
        str(metadata["workspace_id"])
        for metadata in records.get("metadatas") or []
        if metadata and metadata.get("workspace_id")
    }
    for workspace_id in workspace_ids:
        collection.delete(where={"workspace_id": workspace_id})
        shutil.rmtree(_workspace_upload_dir(workspace_id), ignore_errors=True)
    temporary_uploads = Path(settings.uploads_path) / "temporary"
    if temporary_uploads.exists():
        for entry in temporary_uploads.iterdir():
            if entry.is_dir():
                shutil.rmtree(entry, ignore_errors=True)


async def expire_idle_workspaces() -> None:
    while True:
        await asyncio.sleep(settings.workspace_cleanup_interval_seconds)
        cutoff = monotonic() - settings.workspace_idle_seconds
        with _workspaces_lock:
            expired = [workspace for workspace in _workspaces_by_id.values() if workspace.last_activity <= cutoff]
        for workspace in expired:
            with workspace.lock:
                with _workspaces_lock:
                    if _workspaces_by_id.get(workspace.workspace_id) is not workspace or workspace.last_activity > cutoff:
                        continue
                    _workspaces_by_id.pop(workspace.workspace_id, None)
                    _workspaces_by_token.pop(workspace.token_digest, None)
                _remove_workspace_data(workspace)


def require_workspace(request: Request) -> TemporaryWorkspace | None:
    if not settings.temporary_workspaces_enabled:
        return None
    token = request.headers.get("X-Workspace-Token", "").strip()
    if not token:
        raise HTTPException(status_code=401, detail="Create or restore your temporary workspace to continue.")
    token_digest = sha256(token.encode("utf-8")).hexdigest()
    now = monotonic()
    with _workspaces_lock:
        workspace = _workspaces_by_token.get(token_digest)
        if workspace is None:
            raise HTTPException(status_code=401, detail="This temporary workspace expired. Create a new one.")
        if now - workspace.last_activity >= settings.workspace_idle_seconds:
            _workspaces_by_token.pop(token_digest, None)
            _workspaces_by_id.pop(workspace.workspace_id, None)
            expired = True
        else:
            workspace.last_activity = now
            expired = False
    if expired:
        with workspace.lock:
            _remove_workspace_data(workspace)
        raise HTTPException(status_code=401, detail="This temporary workspace expired. Create a new one.")
    return workspace


def workspace_filter(workspace: TemporaryWorkspace | None) -> dict[str, str] | None:
    return {"workspace_id": workspace.workspace_id} if workspace else None
