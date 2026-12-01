import asyncio

from fastapi.responses import JSONResponse

from ..settings import settings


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
