from collections import deque
from hashlib import sha256
import re
import secrets
from threading import Lock
from time import monotonic
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request

from ..services import documents, workspaces
from ..settings import settings

router = APIRouter()


_workspace_creation_hits: dict[str, deque[float]] = {}


_workspace_creation_lock = Lock()


@router.post("/workspaces", status_code=201, tags=["workspaces"])
def create_temporary_workspace(request: Request) -> dict[str, int | str]:
    if not settings.temporary_workspaces_enabled:
        raise HTTPException(status_code=404, detail="Temporary workspaces are not enabled.")
    now = monotonic()
    client_ip = request.client.host if request.client else "unknown"
    token = request.headers.get("X-Workspace-Token", "").strip()
    if token and not re.fullmatch(r"[A-Za-z0-9_-]{40,64}", token):
        raise HTTPException(status_code=400, detail="The workspace token is invalid. Refresh the page to start a new workspace.")
    token = token or secrets.token_urlsafe(32)
    digest = sha256(token.encode("utf-8")).hexdigest()
    with workspaces._workspaces_lock, _workspace_creation_lock:
        # Repeated requests from the same browser session reuse one workspace.
        existing = workspaces._workspaces_by_token.get(digest)
        if existing:
            existing.last_activity = now
            return {"workspace_token": token, "expires_after_idle_seconds": settings.workspace_idle_seconds}
        if len(workspaces._workspaces_by_id) >= settings.max_active_workspaces:
            raise HTTPException(status_code=503, detail="All temporary workspaces are currently in use. Try again shortly.")
        hits = _workspace_creation_hits.setdefault(client_ip, deque())
        while hits and hits[0] <= now - 60:
            hits.popleft()
        if len(hits) >= 5:
            raise HTTPException(status_code=429, detail="Too many temporary workspaces were created. Wait a minute and try again.")
        hits.append(now)
        workspace_id = uuid4().hex
        workspace = workspaces.TemporaryWorkspace(workspace_id, digest, now)
        workspaces._workspaces_by_token[digest] = workspace
        workspaces._workspaces_by_id[workspace_id] = workspace
    if settings.environment == "development":
        try:
            documents.seed_workspace_sample_document(workspace)
        except Exception:
            with workspaces._workspaces_lock:
                workspaces._workspaces_by_token.pop(digest, None)
                workspaces._workspaces_by_id.pop(workspace_id, None)
            workspaces._remove_workspace_data(workspace)
            raise
    return {"workspace_token": token, "expires_after_idle_seconds": settings.workspace_idle_seconds}
