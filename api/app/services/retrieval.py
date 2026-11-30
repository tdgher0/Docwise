import re

from ..settings import settings
from . import documents, vector_store, workspaces


def retrieve_from_collection(
    collection,
    question: str,
    limit: int,
    embedding_provider: str | None = None,
    workspace: workspaces.TemporaryWorkspace | None = None,
) -> list[dict[str, object]]:
    provider = "local" if settings.demo_read_only or settings.temporary_workspaces_enabled else (embedding_provider or settings.embedding_provider)
    where = workspaces.workspace_filter(workspace)
    if not documents.collection_has_documents(collection, workspace):
        return []
    query_embedding = vector_store.embed_documents([question], provider=provider)[0]
    matches = collection.query(query_embeddings=[query_embedding], n_results=limit, where=where)
    ids = (matches.get("ids") or [[]])[0]
    texts = (matches.get("documents") or [[]])[0]
    metadatas = (matches.get("metadatas") or [[]])[0]
    distances = (matches.get("distances") or [[]])[0]
    return [
        {"chunk_id": chunk_id, "text": text, "source": metadata.get("filename", "Unknown source"),
         "source_id": metadata.get("source_id", ""), "chunk_index": metadata.get("chunk_index", 0),
         "page_number": metadata.get("page_number"), "distance": distance}
        for chunk_id, text, metadata, distance in zip(ids, texts, metadatas, distances, strict=False)
        if metadata is not None
    ]


def retrieve(question: str, limit: int, workspace: workspaces.TemporaryWorkspace | None = None) -> list[dict[str, object]]:
    return retrieve_from_collection(vector_store.get_collection(), question, limit, workspace=workspace)


def is_document_overview_question(question: str) -> bool:
    words = set(re.findall(r"[a-z0-9]+", question.casefold()))
    document_terms = {
        "document", "documents", "file", "files", "handbook", "report", "pdf", "docx",
        "speech", "speeches", "presentation", "presentations", "talk", "talks", "keynote",
        "keynotes", "lecture", "lectures", "transcript", "transcripts", "address", "conference",
        "article", "essay", "paper", "thesis", "manual", "guide",
    }
    overview_terms = {"about", "overview", "summary", "summarize", "summarise", "describe", "cover", "covers", "content"}
    if words & document_terms and words & overview_terms:
        return True
    return bool(words & {"this", "that", "it"} and words & {"about", "overview", "summary", "summarize", "summarise"})


def retrieve_document_overview(
    collection,
    workspace: workspaces.TemporaryWorkspace | None = None,
    chunks_per_document: int = 5,
    question: str | None = None,
) -> list[dict[str, object]]:
    """Select chunks spread across each file so overview questions see its main topics."""
    where = workspaces.workspace_filter(workspace)
    records = collection.get(where=where, include=["documents", "metadatas"]) if where else collection.get(include=["documents", "metadatas"])
    grouped: dict[str, list[dict[str, object]]] = {}
    ids = records.get("ids") or []
    documents = records.get("documents") or []
    metadatas = records.get("metadatas") or []
    for chunk_id, text, metadata in zip(ids, documents, metadatas, strict=False):
        if not metadata:
            continue
        source_id = str(metadata.get("source_id", ""))
        grouped.setdefault(source_id, []).append({
            "chunk_id": chunk_id,
            "text": text,
            "source": metadata.get("filename", "Unknown source"),
            "source_id": source_id,
            "chunk_index": int(metadata.get("chunk_index", 0)),
            "page_number": metadata.get("page_number"),
            "distance": 0.0,
        })

    selected: list[dict[str, object]] = []
    for chunks in grouped.values():
        chunks.sort(key=lambda item: int(item["chunk_index"]))
        count = min(chunks_per_document, len(chunks))
        if count == len(chunks):
            selected.extend(chunks)
        elif count == 1:
            selected.append(chunks[0])
        else:
            positions = sorted({round(index * (len(chunks) - 1) / (count - 1)) for index in range(count)})
            selected.extend(chunks[position] for position in positions)

    if question and grouped:
        generic_terms = _QUERY_STOP_WORDS | {
            "document", "documents", "file", "files", "pdf", "docx", "txt", "md", "overview", "summary",
            "summarize", "summarise", "describe", "cover", "covers", "content",
        }
        hint_terms = {
            term for term in re.findall(r"[a-z0-9]+", question.casefold())
            if term not in generic_terms and len(term) > 2
        }
        if hint_terms:
            source_scores: dict[str, int] = {}
            for source_id, chunks in grouped.items():
                filename_terms = set(re.findall(r"[a-z0-9]+", str(chunks[0]["source"]).casefold()))
                content_terms = {
                    term for chunk in chunks
                    for term in re.findall(r"[a-z0-9]+", str(chunk["text"]).casefold())
                }
                source_scores[source_id] = (
                    3 * len(hint_terms & filename_terms) + len(hint_terms & content_terms)
                )
            best_score = max(source_scores.values(), default=0)
            if best_score:
                matching_sources = {source_id for source_id, score in source_scores.items() if score == best_score}
                selected = [item for item in selected if str(item["source_id"]) in matching_sources]
    return selected


_QUERY_STOP_WORDS = {
    "a", "about", "after", "also", "an", "and", "are", "as", "at", "be", "can",
    "could", "did", "do", "does", "each", "for", "from", "get", "give", "have",
    "how", "i", "in", "is", "it", "me", "my", "of", "on", "or", "say", "should",
    "tell", "that", "the", "their", "them", "these", "this", "to", "up", "us", "was",
    "we", "what", "when", "where", "which", "who", "why", "will", "with", "would",
    "you", "your", "company", "employee", "employees", "handbook", "policy",
}

_QUESTION_WORDS = {
    "about", "are", "can", "could", "did", "do", "does", "explain", "for", "from",
    "has", "have", "how", "is", "me", "of", "on", "should", "summarize", "summarise",
    "tell", "the", "this", "that", "what", "when", "where", "which", "who", "why", "with",
    "would",
}
_QUESTION_AUXILIARIES = {
    "are", "can", "could", "did", "do", "does", "has", "have", "is", "should", "was", "were", "will", "would",
}


def _one_edit_apart(left: str, right: str) -> bool:
    """Return whether words differ by one insertion, deletion, substitution, or adjacent swap."""
    if abs(len(left) - len(right)) > 1:
        return False
    if len(left) == len(right):
        differences = [index for index, (a, b) in enumerate(zip(left, right, strict=True)) if a != b]
        if len(differences) == 1:
            return True
        if len(differences) == 2:
            first, second = differences
            return second == first + 1 and left[first] == right[second] and left[second] == right[first]
        return False

    shorter, longer = sorted((left, right), key=len)
    short_index = long_index = skipped = 0
    while short_index < len(shorter) and long_index < len(longer):
        if shorter[short_index] == longer[long_index]:
            short_index += 1
            long_index += 1
            continue
        if skipped:
            return False
        skipped = 1
        long_index += 1
    return skipped == 0 or (short_index == len(shorter) and long_index == len(longer))


def correct_question_typos(question: str, results: list[dict[str, object]]) -> str:
    """Repair clear one-character typos using question words and retrieved evidence vocabulary."""
    tokens = re.findall(r"[A-Za-z0-9']+|[^A-Za-z0-9']+", question)
    word_positions = [index for index, token in enumerate(tokens) if re.fullmatch(r"[A-Za-z0-9']+", token)]
    vocabulary = set(_QUESTION_WORDS)
    for result in results:
        vocabulary.update(re.findall(r"[a-z0-9]+", str(result.get("text", "")).casefold()))

    for word_index, token_index in enumerate(word_positions):
        original = tokens[token_index]
        word = original.casefold()
        if len(word) < 3 or word in vocabulary:
            continue
        candidates = {candidate for candidate in vocabulary if len(candidate) >= 3 and _one_edit_apart(word, candidate)}
        if not candidates:
            continue

        replacement = None
        following_word = (
            tokens[word_positions[word_index + 1]].casefold()
            if word_index + 1 < len(word_positions)
            else ""
        )
        # A misspelled opening word before a question auxiliary is usually "what"
        # in patterns such as "ehat is this speech about?".
        if word_index == 0 and following_word in _QUESTION_AUXILIARIES and "what" in candidates:
            replacement = "what"
        else:
            question_candidates = candidates & _QUESTION_WORDS
            if len(question_candidates) == 1:
                replacement = next(iter(question_candidates))
            elif len(candidates) == 1:
                replacement = next(iter(candidates))

        if replacement:
            if original[:1].isupper():
                replacement = replacement.capitalize()
            tokens[token_index] = replacement

    corrected = "".join(tokens)
    if corrected != question:
        corrected = corrected[:1].upper() + corrected[1:]
        if corrected[-1:] not in ".?!":
            corrected += "?"
    return corrected


def retrieve_with_correction(
    question: str,
    limit: int,
    workspace: workspaces.TemporaryWorkspace | None = None,
) -> tuple[str, list[dict[str, object]]]:
    """Retry retrieval with clear typo repairs when the original query has no evidence."""
    collection = vector_store.get_collection()
    initial = retrieve_from_collection(collection, question, limit, workspace=workspace)
    relevant = select_relevant_results(question, initial)
    if relevant:
        return question, relevant

    corrected_question = correct_question_typos(question, initial)
    if corrected_question == question:
        return question, relevant

    corrected_results = retrieve_from_collection(collection, corrected_question, limit, workspace=workspace)
    return corrected_question, select_relevant_results(corrected_question, corrected_results)


def select_relevant_results(
    question: str,
    results: list[dict[str, object]],
) -> list[dict[str, object]]:
    """Keep strong semantic matches or matches with support from query keywords."""
    query_terms = {
        term for term in re.findall(r"[a-z0-9]+", question.casefold())
        if term not in _QUERY_STOP_WORDS and len(term) > 1
    }
    selected = []
    for result in results:
        distance = float(result["distance"])
        if distance > settings.retrieval_max_distance:
            continue
        if distance <= settings.retrieval_strong_match_distance:
            selected.append(result)
            continue
        passage_terms = set(re.findall(r"[a-z0-9]+", str(result["text"]).casefold()))
        overlap = query_terms & passage_terms
        required_overlap = 1 if len(query_terms) <= 2 else 2
        if len(overlap) >= required_overlap:
            selected.append(result)
    return selected
