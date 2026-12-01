"""Select and validate source quotes displayed separately from generated answers."""

import re

from .query_terms import QUERY_STOP_WORDS


def extract_relevant_quotes(
    question: str,
    answer: str,
    sources: list[dict[str, object]],
    max_quotes: int = 3,
) -> list[dict[str, object]]:
    """Select short, exact source sentences that support an answer."""
    question_terms = {
        term for term in re.findall(r"[a-z0-9]+", question.casefold())
        if term not in QUERY_STOP_WORDS and len(term) > 1
    }
    answer_terms = {
        term for term in re.findall(r"[a-z0-9]+", answer.casefold())
        if term not in QUERY_STOP_WORDS and len(term) > 1
    }
    number_terms = {
        "zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten",
        "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen",
        "nineteen", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety",
        "hundred", "thousand",
    }
    answer_numbers = set(re.findall(r"\b\d+\b", answer)) | (answer_terms & number_terms)

    def normalize_term(term: str) -> str:
        if term.startswith("approv"):
            return "approve"
        if term.endswith("ies") and len(term) > 4:
            return term[:-3] + "y"
        if term.endswith("s") and len(term) > 3:
            return term[:-1]
        return term

    question_terms = {normalize_term(term) for term in question_terms}
    answer_terms = {normalize_term(term) for term in answer_terms}
    answer_detail_terms = answer_terms - question_terms
    candidates: list[tuple[int, int, int, int, dict[str, object], str]] = []
    for source_rank, source in enumerate(sources):
        normalized = re.sub(r"\s+", " ", str(source.get("text", ""))).strip()
        sentences = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\"'])", normalized)
        for sentence in sentences:
            quote = sentence.strip(" \t\r\n-–—")
            quote = re.sub(r"^(?:[A-Za-z][A-Za-z0-9 &/'-]{0,70}\s*[-=]{3,}\s*)+", "", quote).strip()
            if len(quote) < 20 or quote[-1:] not in ".!?":
                continue
            sentence_terms = {
                normalize_term(term)
                for term in re.findall(r"[a-z0-9]+", quote.casefold())
            }
            sentence_numbers = set(re.findall(r"\b\d+\b", quote)) | (sentence_terms & number_terms)
            if answer_numbers and sentence_numbers and not answer_numbers.intersection(sentence_numbers):
                continue
            question_overlap = len(question_terms & sentence_terms)
            answer_overlap = len(answer_terms & sentence_terms)
            detail_overlap = len(answer_detail_terms & sentence_terms)
            score = answer_overlap * 3 + detail_overlap * 2 + question_overlap
            if answer_overlap >= 3:
                candidates.append((score, answer_overlap, question_overlap, -source_rank, source, quote))

    candidates.sort(key=lambda candidate: candidate[:4], reverse=True)
    selected: list[dict[str, object]] = []
    selected_chunks: set[str] = set()
    for _, answer_overlap, _, _, source, quote in candidates:
        if answer_overlap < 3:
            continue
        chunk_id = str(source.get("chunk_id", ""))
        if chunk_id in selected_chunks:
            continue
        selected_chunks.add(chunk_id)
        selected.append({
            "label": source.get("label", ""),
            "source": source.get("source", "Unknown source"),
            "source_id": source.get("source_id", ""),
            "chunk_id": source.get("chunk_id", ""),
            "chunk_index": source.get("chunk_index", 0),
            "page_number": source.get("page_number"),
            "quote": quote,
        })
        if len(selected) >= max_quotes:
            break
    return selected


def validate_source_quotes(
    suggestions: list[dict[str, str]],
    sources: list[dict[str, object]],
) -> list[dict[str, object]]:
    """Accept model quotes only when their exact text appears in retrieved evidence."""
    source_by_label = {str(source.get("label", "")): source for source in sources}
    validated: list[dict[str, object]] = []
    seen: set[tuple[str, str]] = set()
    for suggestion in suggestions:
        if not isinstance(suggestion, dict):
            continue
        label = str(suggestion.get("label", "")).strip().upper()
        quote = re.sub(r"\s+", " ", str(suggestion.get("quote", ""))).strip()
        source = source_by_label.get(label)
        if source is None or not quote:
            continue
        source_text = re.sub(r"\s+", " ", str(source.get("text", ""))).strip().casefold()
        normalized_quote = re.sub(r"\s+", " ", quote).strip().casefold()
        if normalized_quote not in source_text:
            continue
        signature = (label, normalized_quote)
        if signature in seen:
            continue
        seen.add(signature)
        validated.append({
            "label": label,
            "source": source.get("source", "Unknown source"),
            "source_id": source.get("source_id", ""),
            "chunk_id": source.get("chunk_id", ""),
            "chunk_index": source.get("chunk_index", 0),
            "page_number": source.get("page_number"),
            "quote": quote,
        })
        if len(validated) >= 3:
            break
    return validated
