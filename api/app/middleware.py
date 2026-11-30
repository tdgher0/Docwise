import asyncio
from collections import deque
from hashlib import sha256
from threading import Lock
from time import monotonic

from fastapi import Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .services import workspaces
from .observability import RequestObservabilityMiddleware
from .settings import settings


_UPLOAD_SLOTS = asyncio.Semaphore(2)


class RequestBodyLimitMiddleware:
    """Bound request bodies and limit simultaneous uploads per API process."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] not in {"POST", "PUT", "PATCH"}:
            await self.app(scope, receive, send)
            return

        is_upload = scope["method"] == "POST" and scope["path"] == "/documents/upload"
        if is_upload:
            try:
                await asyncio.wait_for(_UPLOAD_SLOTS.acquire(), timeout=10)
            except asyncio.TimeoutError:
                response = JSONResponse(
                    status_code=503,
                    content={"detail": "Document processing is busy. Wait briefly and try again."},
                    headers={"Retry-After": "10"},
                )
                await response(scope, receive, send)
                return

        try:
            await self._read_and_forward(scope, receive, send, is_upload)
        finally:
            if is_upload:
                _UPLOAD_SLOTS.release()

    async def _read_and_forward(self, scope, receive, send, is_upload):
        limit = settings.max_upload_bytes + 64 * 1024 if is_upload else 1024 * 1024
        content_length = next(
            (value.decode("latin-1") for key, value in scope.get("headers", []) if key == b"content-length"),
            None,
        )
        if content_length and content_length.isdigit() and int(content_length) > limit:
            response = JSONResponse(status_code=413, content={"detail": "The request body is larger than the allowed size."})
            await response(scope, receive, send)
            return

        # Buffer a bounded body, then replay it for FastAPI. This also protects
        # clients that stream data without sending a Content-Length header.
        messages = []
        received = 0
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                messages.append(message)
                break
            received += len(message.get("body", b""))
            if received > limit:
                detail = "The uploaded file is larger than the allowed file size." if is_upload else "The request body is larger than the allowed size."
                response = JSONResponse(status_code=413, content={"detail": detail})
                await response(scope, receive, send)
                return
            messages.append(message)
            if not message.get("more_body", False):
                break

        async def replay_body():
            return messages.pop(0) if messages else {"type": "http.request", "body": b"", "more_body": False}

        await self.app(scope, replay_body, send)


_demo_question_requests: dict[str, deque[float]] = {}


_demo_question_requests_lock = Lock()


_demo_question_requests_global: deque[float] = deque()


_DEMO_DAILY_WINDOW_SECONDS = 24 * 60 * 60


async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    if settings.environment == "production":
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    return response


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


_workspace_upload_requests: dict[str, deque[float]] = {}


_workspace_upload_requests_lock = Lock()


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


def configure_middleware(app) -> None:
    app.add_middleware(RequestObservabilityMiddleware)
    app.add_middleware(RequestBodyLimitMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origin_list,
        # Next.js may choose 3002+ when older local dev servers hold 3000/3001.
        # Keep this convenience limited to loopback origins in development.
        allow_origin_regex=(
            r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$"
            if settings.environment == "development"
            else None
        ),
        allow_credentials=False,
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["Content-Type", "Authorization", "X-Workspace-Token"],
    )
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.allowed_host_list)
    for middleware in (add_security_headers, limit_public_questions, limit_workspace_uploads):
        app.middleware("http")(middleware)
