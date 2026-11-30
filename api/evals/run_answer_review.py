"""Generate an answer review report using the configured Gemini API key."""

import argparse
import json
import re
from pathlib import Path

import chromadb
from chromadb.utils.embedding_functions import ONNXMiniLM_L6_V2
from fastapi import HTTPException

from app.services.answer_generation import (
    PROMPT_VERSION,
    extract_relevant_quotes,
    generate_grounded_answer,
    validate_source_quotes,
)
from app.services.documents import extract_pages, split_text
from app.services.retrieval import (
    correct_question_typos,
    is_document_overview_question,
    retrieve_document_overview,
    retrieve_from_collection,
    select_relevant_results,
)
from app.settings import settings

API_DIR = Path(__file__).resolve().parents[1]
DEFAULT_DOCUMENTS = [API_DIR / "sample_data" / "sample_company_handbook.txt"]
FIXTURES_DIR = API_DIR / "evals" / "fixtures"
DEFAULT_DOCUMENTS.extend(sorted(
    path for pattern in ("*.txt", "*.docx")
    for path in FIXTURES_DIR.glob(pattern)
))
DEFAULT_HOLDOUT = API_DIR / "evals" / "datasets" / "retrieval_holdout.json"
REPORT_PATH = API_DIR / "evals" / "reports" / "answer-review-latest.json"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--k", type=int, default=5, help="Number of passages to retrieve (default: 5).")
    parser.add_argument("--document", type=Path, action="append", help="Document to index; repeat this option to review multiple files.")
    parser.add_argument("--source-name", help="Filename to show in citations (defaults to the local file name).")
    parser.add_argument("--dataset", type=Path, default=DEFAULT_HOLDOUT, help="JSON question dataset to review.")
    parser.add_argument("--output", type=Path, default=REPORT_PATH, help="Where to write the review report.")
    args = parser.parse_args()
    if args.k < 1:
        parser.error("--k must be at least 1")
    if settings.chat_provider != "gemini":
        parser.error("Answer reviews use Gemini: set CHAT_PROVIDER=gemini in api/.env.")
    if not settings.gemini_api_key:
        parser.error("Add your free-tier GEMINI_API_KEY to api/.env before running answer review.")

    document_paths = [path.expanduser().resolve() for path in (args.document or DEFAULT_DOCUMENTS)]
    dataset_path = args.dataset.expanduser().resolve()
    if args.source_name and len(document_paths) != 1:
        parser.error("--source-name can only be used with one --document")
    source_names = {
        path: (args.source_name if args.source_name else path.name)
        for path in document_paths
    }
    cases = json.loads(dataset_path.read_text(encoding="utf-8"))
    client = chromadb.EphemeralClient()
    collection = client.create_collection(
        name="knowledge_hub_answer_eval",
        metadata={
            "hnsw:space": "cosine",
            "embedding_provider": "local",
            "embedding_model": ONNXMiniLM_L6_V2.MODEL_NAME,
        },
        embedding_function=ONNXMiniLM_L6_V2(),
    )
    ids, chunks, metadata = [], [], []
    for document_path in document_paths:
        source_name = source_names[document_path]
        chunks_with_pages = [
            (chunk, page_number)
            for page_text, page_number in extract_pages(source_name, document_path.read_bytes())
            for chunk in split_text(page_text)
        ]
        if not chunks_with_pages:
            parser.error(f"No readable text found in {document_path}")
        source_id = document_path.stem
        for index, (chunk, page_number) in enumerate(chunks_with_pages):
            ids.append(f"{source_id}:{index}")
            chunks.append(chunk)
            metadata.append({
                "source_id": source_id,
                "filename": source_name,
                "chunk_index": index,
                **({"page_number": page_number} if page_number is not None else {}),
            })
    collection.add(ids=ids, documents=chunks, metadatas=metadata)

    rows = []
    try:
        for case in cases:
            question = str(case["question"])
            if is_document_overview_question(question):
                retrieved = retrieve_document_overview(collection, question=question)
                interpreted_question = correct_question_typos(question, retrieved)
                sources = select_relevant_results(interpreted_question, retrieved)
            else:
                retrieved = retrieve_from_collection(collection, question, args.k, embedding_provider="local")
                interpreted_question = question
                sources = select_relevant_results(question, retrieved)
                if not sources:
                    interpreted_question = correct_question_typos(question, retrieved)
                    if interpreted_question != question:
                        retrieved = retrieve_from_collection(
                            collection, interpreted_question, args.k, embedding_provider="local"
                        )
                        sources = select_relevant_results(interpreted_question, retrieved)
            source_sections = []
            for index, result in enumerate(sources, start=1):
                label = f"S{index}"
                location = (
                    f"Page {result['page_number']}"
                    if result["page_number"]
                    else f"Passage {int(result['chunk_index']) + 1}"
                )
                source_sections.append(
                    f"[{label}] File: {result['source']} | {location}\n{result['text']}"
                )
            try:
                answer, quote_suggestions = (
                    generate_grounded_answer(interpreted_question, source_sections)
                    if sources
                    else ("I couldn't find a reliable answer in your uploaded documents.", [])
                )
            except HTTPException as error:
                parser.exit(1, f"Answer generation failed for {case['id']}: {error.detail}\n")
            labelled_sources = [
                {**result, "label": f"S{index}"}
                for index, result in enumerate(sources, start=1)
            ]
            source_quotes = validate_source_quotes(quote_suggestions, labelled_sources)
            if not source_quotes:
                source_quotes = extract_relevant_quotes(interpreted_question, answer, labelled_sources)
            if interpreted_question != question and sources:
                answer = f'I understood your question as: "{interpreted_question}"\n\n{answer}'
            source_by_label = {f"S{index}": result for index, result in enumerate(sources, start=1)}
            normalize = lambda value: re.sub(r"\s+", " ", str(value)).strip().casefold()
            quotes_match_passages = bool(source_quotes) and all(
                quote["label"] in source_by_label
                and normalize(quote["quote"]) in normalize(source_by_label[str(quote["label"])]["text"])
                for quote in source_quotes
            )
            inline_citations_absent = re.search(r"\[S\d+\]", answer, flags=re.IGNORECASE) is None
            expected_page = case.get("expected_page")
            expected_page_quoted = (
                any(quote["page_number"] == expected_page for quote in source_quotes)
                if expected_page is not None
                else None
            )
            rows.append({
                "id": case["id"],
                "question": question,
                "interpreted_question": interpreted_question,
                "answerable": case["answerable"],
                "category": case.get("category", "unspecified"),
                "reference_answer": case.get("reference_answer", ""),
                "expected_facts": case.get("expected_facts", []),
                "expected_page": expected_page,
                "generated_answer": answer,
                "source_quotes": source_quotes,
                "sources": [
                    {
                        "label": f"S{index}",
                        "source": result["source"],
                        "page_number": result["page_number"],
                        "chunk_index": result["chunk_index"],
                        "text": result["text"],
                    }
                    for index, result in enumerate(sources, start=1)
                ],
                "inline_citations_absent": inline_citations_absent,
                "source_quotes_match_passages": quotes_match_passages,
                "has_source_quote": bool(source_quotes),
                "expected_page_quoted": expected_page_quoted,
                "manual_review": {
                    "correctness_1_to_5": None,
                    "faithfulness_1_to_5": None,
                    "relevance_1_to_5": None,
                    "source_quote_support_1_to_5": None,
                    "notes": "",
                },
            })
    finally:
        client.clear_system_cache()

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps({
        "provider": "Gemini API (free-tier use depends on Google AI Studio project and quotas)",
        "model": settings.gemini_model,
        "prompt_version": PROMPT_VERSION,
        "embedding_model": ONNXMiniLM_L6_V2.MODEL_NAME,
        "documents": [source_names[path] for path in document_paths],
        "dataset": str(dataset_path),
        "cases": rows,
        "source_quote_integrity_rate": (
            sum(bool(row["source_quotes_match_passages"]) for row in rows if row["has_source_quote"])
            / sum(bool(row["has_source_quote"]) for row in rows)
            if any(bool(row["has_source_quote"]) for row in rows)
            else None
        ),
        "inline_citation_free_rate": (
            sum(bool(row["inline_citations_absent"]) for row in rows) / len(rows) if rows else 0.0
        ),
        "answerable_source_quote_coverage": (
            sum(bool(row["has_source_quote"]) for row in rows if row["answerable"])
            / sum(bool(row["answerable"]) for row in rows)
            if any(bool(row["answerable"]) for row in rows)
            else 0.0
        ),
        "expected_page_quote_rate": (
            sum(bool(row["expected_page_quoted"]) for row in rows if row["answerable"] and row["expected_page_quoted"] is not None)
            / sum(bool(row["answerable"]) and row["expected_page_quoted"] is not None for row in rows)
            if any(bool(row["answerable"]) and row["expected_page_quoted"] is not None for row in rows)
            else None
        ),
    }, indent=2), encoding="utf-8")
    print(f"Answer review report written to {args.output}")
    print("Read generated answers and fill in each manual_review score before accepting a model or prompt change.")


if __name__ == "__main__":
    main()
