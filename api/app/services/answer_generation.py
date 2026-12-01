import json
import re
from time import perf_counter
from urllib.error import HTTPError, URLError

from fastapi import HTTPException
from openai import APIConnectionError

from ..observability import logger as app_logger
from ..settings import settings
from .answer_prompt import PROMPT_VERSION, build_grounding_prompt
from .answer_quotes import extract_relevant_quotes, validate_source_quotes
from .answer_providers import request_gemini, request_ollama, request_openai


def _parse_answer_payload(output_text: str) -> tuple[str, list[dict[str, str]]]:
    """Reject malformed model output instead of presenting it as a grounded answer."""
    try:
        payload = json.loads(output_text)
    except json.JSONDecodeError as error:
        raise HTTPException(status_code=502, detail="The answer provider returned an invalid response. Try again.") from error
    if not isinstance(payload, dict) or not isinstance(payload.get("answer"), str):
        raise HTTPException(status_code=502, detail="The answer provider returned an invalid response. Try again.")

    answer = payload["answer"].strip()
    if not answer or len(answer) > 4000:
        raise HTTPException(status_code=502, detail="The answer provider returned an invalid response. Try again.")

    quotes = payload.get("quotes", [])
    if not isinstance(quotes, list):
        quotes = []
    valid_quotes = [
        {"label": item["label"].strip(), "quote": item["quote"].strip()}
        for item in quotes[:3]
        if isinstance(item, dict)
        and isinstance(item.get("label"), str)
        and isinstance(item.get("quote"), str)
        and item["label"].strip()
        and item["quote"].strip()
    ]
    return answer, valid_quotes


def _log_provider_result(started: float, *, success: bool, error_type: str | None = None, attempt: int = 1) -> None:
    app_logger.info(
        "answer_provider_complete" if success else "answer_provider_failed",
        extra={
            "provider": settings.chat_provider,
            "model": settings.gemini_model if settings.chat_provider == "gemini" else settings.chat_model,
            "duration_ms": round((perf_counter() - started) * 1000, 1),
            "attempt": attempt,
            "error_type": error_type,
        },
    )


def generate_grounded_answer(
    question: str,
    source_sections: list[str],
) -> tuple[str, list[dict[str, str]]]:
    """Generate a grounded answer and validate the provider response shape."""
    instructions, user_input = build_grounding_prompt(question, source_sections)
    started = perf_counter()
    attempt_count = 1
    try:
        if settings.chat_provider == "ollama":
            output_text = request_ollama(instructions, user_input)
        elif settings.chat_provider == "gemini":
            output_text, attempt_count = request_gemini(instructions, user_input)
        else:
            output_text = request_openai(instructions, user_input)

        answer_text, quote_suggestions = _parse_answer_payload(output_text)
        if settings.chat_provider == "gemini":
            answer_text = re.sub(r"\s*\[(?:S\d+)(?:\s*,\s*S\d+)*\]", "", answer_text).strip()
            if not answer_text:
                raise HTTPException(status_code=502, detail="The Gemini model returned no answer text. Try asking again.")
        _log_provider_result(started, success=True, attempt=attempt_count)
        return answer_text, quote_suggestions
    except HTTPException:
        _log_provider_result(started, success=False, error_type="HTTPException", attempt=attempt_count)
        raise
    except HTTPError as error:
        _log_provider_result(started, success=False, error_type=f"HTTP{error.code}", attempt=attempt_count)
        if settings.chat_provider == "ollama":
            raise HTTPException(status_code=503, detail="Ollama could not run the selected local model.") from error
        if settings.chat_provider == "gemini" and error.code == 429:
            raise HTTPException(
                status_code=503,
                detail="The Gemini free-tier request limit was reached. Try again after its quota resets.",
            ) from error
        if settings.chat_provider == "gemini" and error.code == 503:
            raise HTTPException(
                status_code=503,
                detail="Gemini is temporarily overloaded. The app retried once; wait a little and try again.",
            ) from error
        raise HTTPException(status_code=502, detail="The answer provider rejected the request. Check its model and API settings.") from error
    except (URLError, TimeoutError) as error:
        _log_provider_result(started, success=False, error_type=type(error).__name__, attempt=attempt_count)
        if settings.chat_provider == "gemini":
            reason = error.reason if isinstance(error, URLError) else error
            reason_text = str(reason)
            if settings.gemini_api_key:
                reason_text = reason_text.replace(settings.gemini_api_key, "[hidden]")
            reason_text = reason_text[:240]
            raise HTTPException(
                status_code=503,
                detail=f"The Gemini API connection failed ({reason_text}). Check your internet connection, VPN, or firewall, then retry.",
            ) from error
        detail = (
            f"The local Ollama model is unavailable. Start Ollama and download {settings.chat_model}, then try again."
            if settings.chat_provider == "ollama"
            else "The OpenAI API connection failed. Check its key, network access, and model settings, then retry."
        )
        raise HTTPException(status_code=503, detail=detail) from error
    except APIConnectionError as error:
        _log_provider_result(started, success=False, error_type=type(error).__name__, attempt=attempt_count)
        raise HTTPException(
            status_code=503,
            detail="The OpenAI API connection failed. Check its key, network access, and model settings, then retry.",
        ) from error
    except Exception as error:
        _log_provider_result(started, success=False, error_type=type(error).__name__, attempt=attempt_count)
        raise HTTPException(status_code=502, detail="The answer service could not complete the request. Check the selected provider and model.") from error
