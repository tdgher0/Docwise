"""Provider-specific request code for grounded answer generation."""

import json
from time import sleep
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from fastapi import HTTPException
from openai import OpenAI

from ..settings import settings


def request_ollama(instructions: str, user_input: str) -> str:
    payload = json.dumps({
        "model": settings.chat_model,
        "stream": False,
        "messages": [
            {"role": "system", "content": instructions},
            {"role": "user", "content": user_input},
        ],
        "options": {"temperature": 0.2},
    }).encode("utf-8")
    request = Request(
        f"{settings.ollama_base_url.rstrip('/')}/api/chat",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urlopen(request, timeout=180) as response:
        text = json.loads(response.read()).get("message", {}).get("content", "").strip()
    if not text:
        raise HTTPException(status_code=502, detail="The local model returned an empty answer. Try asking again.")
    return text


def request_gemini(instructions: str, user_input: str) -> tuple[str, int]:
    if not settings.gemini_api_key:
        raise HTTPException(
            status_code=503,
            detail="Gemini answering is selected but no GEMINI_API_KEY is configured on the API server.",
        )

    payload = json.dumps({
        "systemInstruction": {"parts": [{"text": instructions}]},
        "contents": [{"role": "user", "parts": [{"text": user_input}]}],
        "generationConfig": {
            "temperature": 0.2,
            "maxOutputTokens": 900,
            "responseMimeType": "application/json",
            "responseJsonSchema": {
                "type": "OBJECT",
                "properties": {
                    "answer": {"type": "STRING"},
                    "quotes": {
                        "type": "ARRAY",
                        "items": {
                            "type": "OBJECT",
                            "properties": {"label": {"type": "STRING"}, "quote": {"type": "STRING"}},
                            "required": ["label", "quote"],
                            "propertyOrdering": ["label", "quote"],
                        },
                    },
                },
                "required": ["answer", "quotes"],
                "propertyOrdering": ["answer", "quotes"],
            },
        },
    }).encode("utf-8")
    request = Request(
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"{settings.gemini_model}:generateContent",
        data=payload,
        headers={"Content-Type": "application/json", "x-goog-api-key": settings.gemini_api_key},
        method="POST",
    )

    response_payload = None
    attempt_count = 1
    for attempt in range(2):
        attempt_count = attempt + 1
        try:
            with urlopen(request, timeout=40) as response:
                response_payload = json.loads(response.read())
            break
        except HTTPError as error:
            if error.code != 503 or attempt == 1:
                raise
            sleep(1)

    parts = response_payload.get("candidates", [{}])[0].get("content", {}).get("parts", []) if response_payload else []
    text = "\n".join(
        str(part["text"]).strip()
        for part in parts
        if part.get("text") and not part.get("thought")
    ).strip()
    if not text:
        raise HTTPException(status_code=502, detail="The Gemini model returned an empty answer. Try asking again.")
    return text, attempt_count


def request_openai(instructions: str, user_input: str) -> str:
    if not settings.openai_api_key:
        raise HTTPException(
            status_code=503,
            detail="OpenAI answering is selected but no API key is configured. Select CHAT_PROVIDER=ollama for local, no-API-key answers.",
        )
    response = OpenAI(api_key=settings.openai_api_key).responses.create(
        model=settings.chat_model,
        store=False,
        max_output_tokens=700,
        instructions=instructions,
        input=user_input,
    )
    return response.output_text
