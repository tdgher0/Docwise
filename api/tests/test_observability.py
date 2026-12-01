import asyncio
import unittest
from unittest.mock import patch

from app.middleware.body_limits import RequestBodyLimitMiddleware, _UPLOAD_SLOTS
from app.observability import RequestObservabilityMiddleware


class RequestObservabilityTests(unittest.TestCase):
    def test_adds_request_id_header_without_logging_request_content(self):
        captured = []

        async def app(scope, receive, send):
            await send({"type": "http.response.start", "status": 200, "headers": []})
            await send({"type": "http.response.body", "body": b"ok"})

        async def receive():
            return {"type": "http.request", "body": b"private question text", "more_body": False}

        async def send(message):
            captured.append(message)

        scope = {"type": "http", "method": "GET", "path": "/health", "headers": []}
        asyncio.run(RequestObservabilityMiddleware(app)(scope, receive, send))
        headers = dict(captured[0]["headers"])
        self.assertEqual(captured[0]["status"], 200)
        self.assertEqual(len(headers[b"x-request-id"]), 32)
        self.assertNotIn(b"private question text", headers[b"x-request-id"])

    def test_busy_uploads_get_retryable_response_before_buffering(self):
        captured = []
        app_called = False

        async def app(scope, receive, send):
            nonlocal app_called
            app_called = True

        async def receive():
            raise AssertionError("The request body should not be read while the upload gate is full.")

        async def send(message):
            captured.append(message)

        async def timeout_acquire():
            raise asyncio.TimeoutError

        async def request():
            scope = {"type": "http", "method": "POST", "path": "/documents/upload", "headers": []}
            with patch.object(_UPLOAD_SLOTS, "acquire", new=timeout_acquire):
                await RequestBodyLimitMiddleware(app)(scope, receive, send)

        asyncio.run(request())
        self.assertFalse(app_called)
        self.assertEqual(captured[0]["status"], 503)
        self.assertIn((b"retry-after", b"10"), captured[0]["headers"])


if __name__ == "__main__":
    unittest.main()
