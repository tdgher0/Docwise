from collections import deque
from hashlib import sha256
from threading import Lock
from time import monotonic

from fastapi import Request
from fastapi.responses import JSONResponse

from ..services import workspaces
from ..settings import settings


_demo_question_requests: dict[str, deque[float]] = {}

_demo_question_requests_lock = Lock()

_demo_question_requests_global: deque[float] = deque()

_DEMO_DAILY_WINDOW_SECONDS = 24 * 60 * 60
_workspace_upload_requests: dict[str, deque[float]] = {}
_workspace_upload_requests_lock = Lock()


async def limit_public_questions(request: Request, call_next):
    """Apply per-workspace and global limits to public question endpoints."""
    if (
        not (settings.demo_read_only or settings.temporary_workspaces_enabled)
        or request.method != "POST"
        or request.url.path not in {"/questions/search", "/questions/answer"}
    ):
        return await call_next(request)

    client_ip = request.client.host if request.client else "unknown"
    token = request.headers.get("X-Workspace-Token", "").strip()
    if settings.temporary_workspaces_enabled:
        token_digest = sha256(token.encode("utf-8")).hexdigest() if token else ""
        with workspaces._workspaces_lock:
            if token_digest not in workspaces._workspaces_by_token:
                return await call_next(request)
        client_ip = "workspace:" + token_digest
    now = monotonic()
    cutoff = now - settings.demo_question_window_seconds
    daily_cutoff = now - _DEMO_DAILY_WINDOW_SECONDS
    with _demo_question_requests_lock:
        while _demo_question_requests_global and _demo_question_requests_global[0] <= daily_cutoff:
            _demo_question_requests_global.popleft()
        if len(_demo_question_requests_global) >= settings.demo_question_daily_limit:
            return JSONResponse(
                status_code=429,
                content={"detail": "The public demo daily question limit has been reached. Please try again tomorrow."},
                headers={"Retry-After": str(_DEMO_DAILY_WINDOW_SECONDS)},
            )
        if client_ip not in _demo_question_requests and len(_demo_question_requests) >= 10_000:
            for key in list(_demo_question_requests):
                if not _demo_question_requests[key] or _demo_question_requests[key][-1] <= daily_cutoff:
                    del _demo_question_requests[key]
        if client_ip not in _demo_question_requests and len(_demo_question_requests) >= 10_000:
            return JSONResponse(
                status_code=429,
                content={"detail": "The public demo is busy. Please try again later."},
                headers={"Retry-After": str(settings.demo_question_window_seconds)},
            )
        hits = _demo_question_requests.setdefault(client_ip, deque())
        while hits and hits[0] <= daily_cutoff:
            hits.popleft()
        if len(hits) >= settings.demo_question_daily_limit:
            return JSONResponse(
                status_code=429,
                content={"detail": "The public demo daily question limit has been reached. Please try again tomorrow."},
                headers={"Retry-After": str(_DEMO_DAILY_WINDOW_SECONDS)},
            )
        while hits and hits[0] <= cutoff:
            hits.popleft()
        if len(hits) >= settings.demo_question_limit_per_window:
            return JSONResponse(
                status_code=429,
                content={"detail": "Demo question limit reached. Please wait a few minutes and try again."},
                headers={"Retry-After": str(settings.demo_question_window_seconds)},
            )
        hits.append(now)
        _demo_question_requests_global.append(now)
    return await call_next(request)


async def limit_workspace_uploads(request: Request, call_next):
    if not settings.temporary_workspaces_enabled or request.method != "POST" or request.url.path != "/documents/upload":
        return await call_next(request)
    token = request.headers.get("X-Workspace-Token", "").strip()
    token_digest = sha256(token.encode("utf-8")).hexdigest() if token else ""
    with workspaces._workspaces_lock:
        if token_digest not in workspaces._workspaces_by_token:
            return await call_next(request)
    now = monotonic()
    cutoff = now - settings.demo_question_window_seconds
    with _workspace_upload_requests_lock:
        for key in list(_workspace_upload_requests):
            if not _workspace_upload_requests[key] or _workspace_upload_requests[key][-1] <= cutoff:
                del _workspace_upload_requests[key]
        uploads = _workspace_upload_requests.setdefault(token_digest, deque())
        while uploads and uploads[0] <= cutoff:
            uploads.popleft()
        if len(uploads) >= settings.workspace_upload_limit_per_window:
            return JSONResponse(
                status_code=429,
                content={"detail": "Upload limit reached for this workspace. Wait a few minutes and try again."},
                headers={"Retry-After": str(settings.demo_question_window_seconds)},
            )
        uploads.append(now)
    return await call_next(request)
