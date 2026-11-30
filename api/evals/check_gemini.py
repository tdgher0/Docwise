"""Send one document-free smoke request to the configured Gemini model."""

import json
import sys
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from app.settings import settings


def main() -> int:
    if settings.chat_provider != "gemini":
        print("Set CHAT_PROVIDER=gemini in api/.env first.")
        return 2
    if not settings.gemini_api_key:
        print("GEMINI_API_KEY is missing from api/.env.")
        return 2

    payload = json.dumps({
        "contents": [{"role": "user", "parts": [{"text": "Reply with exactly: OK"}]}],
        "generationConfig": {"temperature": 0, "maxOutputTokens": 16},
    }).encode("utf-8")
    request = Request(
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"{settings.gemini_model}:generateContent",
        data=payload,
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": settings.gemini_api_key,
        },
        method="POST",
    )

    print(f"Checking Gemini model {settings.gemini_model} with one prompt and no document data...")
    try:
        with urlopen(request, timeout=45) as response:
            response_payload = json.loads(response.read())
        parts = response_payload.get("candidates", [{}])[0].get("content", {}).get("parts", [])
        answer = " ".join(str(part["text"]).strip() for part in parts if part.get("text")).strip()
        if not answer:
            print("Gemini responded, but returned no text. Check whether the prompt was blocked.")
            return 1
        print(f"Gemini API is responding. Model reply: {answer}")
        return 0
    except HTTPError as error:
        try:
            error_payload = json.loads(error.read())
            message = error_payload.get("error", {}).get("message", "No error details returned.")
        except (json.JSONDecodeError, UnicodeDecodeError):
            message = "The provider returned an unreadable error response."
        message = str(message).replace(settings.gemini_api_key, "[hidden]")
        retry_after = error.headers.get("Retry-After") if error.headers else None
        print(f"Gemini returned HTTP {error.code}: {message}")
        if retry_after:
            print(f"Retry-After: {retry_after}")
        return 1
    except (URLError, TimeoutError) as error:
        reason = error.reason if isinstance(error, URLError) else error
        reason_text = str(reason).replace(settings.gemini_api_key, "[hidden]")
        print(f"Could not get a response from Gemini: {reason_text}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
