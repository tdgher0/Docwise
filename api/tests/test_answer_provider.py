import json
import unittest
from io import BytesIO
from urllib.error import HTTPError
from unittest.mock import patch

from fastapi import HTTPException

from app.services import answer_generation
from app.settings import settings


class GeminiRetryTests(unittest.TestCase):
    def test_retries_one_temporary_503_then_returns_structured_answer(self):
        model_response = {
            "candidates": [{
                "content": {"parts": [{"text": json.dumps({"answer": "Staff receive twelve weeks.", "quotes": []})}]}
            }]
        }
        first_error = HTTPError("https://example.invalid", 503, "busy", {}, BytesIO(b"busy"))
        with patch.multiple(settings, chat_provider="gemini", gemini_api_key="test-key"), \
             patch("app.services.answer_generation.urlopen", side_effect=[first_error, BytesIO(json.dumps(model_response).encode())]) as request, \
             patch("app.services.answer_generation.sleep") as wait:
            answer, quotes = answer_generation.generate_grounded_answer("How much leave?", ["Staff receive twelve weeks."])

        self.assertEqual(answer, "Staff receive twelve weeks.")
        self.assertEqual(quotes, [])
        self.assertEqual(request.call_count, 2)
        wait.assert_called_once_with(1)
        self.assertEqual(request.call_args.kwargs["timeout"], 40)

    def test_does_not_retry_non_overload_provider_errors(self):
        provider_error = HTTPError("https://example.invalid", 400, "bad request", {}, BytesIO(b"bad"))
        with patch.multiple(settings, chat_provider="gemini", gemini_api_key="test-key"), \
             patch("app.services.answer_generation.urlopen", side_effect=provider_error) as request:
            with self.assertRaises(HTTPException) as raised:
                answer_generation.generate_grounded_answer("Question?", ["A passage."])

        self.assertEqual(raised.exception.status_code, 502)
        self.assertEqual(request.call_count, 1)
        self.assertNotIn("test-key", str(raised.exception.detail))


if __name__ == "__main__":
    unittest.main()
