"""Run deterministic retrieval evaluations against a local document and gold set."""

import argparse
import json
from pathlib import Path

import chromadb
from chromadb.utils.embedding_functions import ONNXMiniLM_L6_V2

from app.services.documents import extract_pages, split_text
from app.services.retrieval import (
    is_document_overview_question,
    retrieve_document_overview,
    retrieve_from_collection,
    select_relevant_results,
)
from app.settings import settings

API_DIR = Path(__file__).resolve().parents[1]
DEFAULT_DATASET = API_DIR / "sample_data" / "sample_questions.json"
DEFAULT_DOCUMENT = API_DIR / "sample_data" / "sample_company_handbook.txt"


def load_eval_cases(dataset_path: Path) -> list[dict[str, object]]:
    cases = json.loads(dataset_path.read_text(encoding="utf-8"))
    if not isinstance(cases, list) or not cases:
        raise ValueError(f"Evaluation dataset is empty or invalid: {dataset_path}")
    return cases


def build_eval_collection(document_path: Path, source_name: str):
    """Index a local fixture in memory without reading or changing app data."""
    client = chromadb.EphemeralClient()
    collection = client.create_collection(
        name="knowledge_hub_eval",
        metadata={
            "hnsw:space": "cosine",
            "embedding_provider": "local",
            "embedding_model": ONNXMiniLM_L6_V2.MODEL_NAME,
        },
        embedding_function=ONNXMiniLM_L6_V2(),
    )
    chunks_with_pages = [
        (chunk, page_number)
        for page_text, page_number in extract_pages(source_name, document_path.read_bytes())
        for chunk in split_text(page_text)
    ]
    if not chunks_with_pages:
        raise ValueError(f"Evaluation document has no readable text: {document_path}")
    collection.add(
        ids=[f"eval-document:{index}" for index in range(len(chunks_with_pages))],
        documents=[chunk for chunk, _ in chunks_with_pages],
        metadatas=[
            {
                "source_id": "eval-document",
                "filename": source_name,
                "chunk_index": index,
                **({"page_number": page_number} if page_number is not None else {}),
            }
            for index, (_, page_number) in enumerate(chunks_with_pages)
        ],
    )
    return client, collection


def evaluate_case(collection, case: dict[str, object], k: int) -> dict[str, object]:
    question = str(case["question"])
    expected_source = case.get("expected_source")
    expected_page = case.get("expected_page")
    evidence = [str(item).casefold() for item in case.get("expected_evidence", [])]
    answerable = bool(case["answerable"])
    results = (
        retrieve_document_overview(collection)
        if is_document_overview_question(question)
        else retrieve_from_collection(collection, question, k, embedding_provider="local")
    )
    accepted = select_relevant_results(question, results)
    retrieved_text = "\n".join(str(result["text"]).casefold() for result in results)
    accepted_text = "\n".join(str(result["text"]).casefold() for result in accepted)
    evidence_found = [phrase for phrase in evidence if phrase in retrieved_text]
    accepted_evidence_found = [phrase for phrase in evidence if phrase in accepted_text]
    def is_relevant(result: dict[str, object]) -> bool:
        source_matches = expected_source is None or result["source"] == expected_source
        page_matches = expected_page is None or result["page_number"] == expected_page
        evidence_matches = any(phrase in str(result["text"]).casefold() for phrase in evidence)
        return source_matches and page_matches and evidence_matches

    ranks = [rank for rank, result in enumerate(results, start=1) if is_relevant(result)]
    first_relevant_rank = min(ranks) if ranks else None
    full_evidence_hit = bool(evidence) and len(evidence_found) == len(evidence)
    accepted_full_evidence_hit = (
        bool(evidence) and len(accepted_evidence_found) == len(evidence)
    )
    expected_page_hit = any(is_relevant(result) for result in results) if expected_page is not None else None
    accepted_expected_page_hit = any(is_relevant(result) for result in accepted) if expected_page is not None else None
    accepted_page_ok = expected_page is None or accepted_expected_page_hit
    abstained = not accepted
    passed = (
        not abstained and accepted_full_evidence_hit and accepted_page_ok
        if answerable
        else abstained
    )

    return {
        "id": case["id"],
        "question": question,
        "category": case["category"],
        "answerable": answerable,
        "expected_source": expected_source,
        "expected_page": expected_page,
        "expected_evidence": evidence,
        "evidence_found": evidence_found,
        "accepted_evidence_found": accepted_evidence_found,
        "evidence_recall": len(evidence_found) / len(evidence) if evidence else None,
        "full_evidence_hit": full_evidence_hit,
        "accepted_full_evidence_hit": accepted_full_evidence_hit,
        "expected_page_hit_at_k": expected_page_hit,
        "accepted_expected_page_hit": accepted_expected_page_hit,
        "first_relevant_rank": first_relevant_rank,
        "reciprocal_rank": 1 / first_relevant_rank if first_relevant_rank else 0.0,
        "abstained": abstained,
        "passed": passed,
        "top_distance": float(results[0]["distance"]) if results else None,
        "results": [
            {
                "rank": rank,
                "source": result["source"],
                "page_number": result["page_number"],
                "distance": float(result["distance"]),
                "evidence_match": is_relevant(result),
                "preview": str(result["text"])[:180],
            }
            for rank, result in enumerate(results, start=1)
        ],
    }


def summarize(rows: list[dict[str, object]]) -> dict[str, object]:
    answerable_rows = [row for row in rows if row["answerable"]]
    unanswerable_rows = [row for row in rows if not row["answerable"]]
    page_rows = [row for row in answerable_rows if row["expected_page"] is not None]
    evidence_scores = [float(row["evidence_recall"]) for row in answerable_rows]
    reciprocal_ranks = [float(row["reciprocal_rank"]) for row in answerable_rows]
    return {
        "cases": len(rows),
        "answerable_cases": len(answerable_rows),
        "unanswerable_cases": len(unanswerable_rows),
        "evidence_recall_at_k": sum(evidence_scores) / len(evidence_scores) if evidence_scores else 0.0,
        "full_evidence_hit_rate_at_k": (
            sum(bool(row["full_evidence_hit"]) for row in answerable_rows) / len(answerable_rows)
            if answerable_rows
            else 0.0
        ),
        "accepted_full_evidence_hit_rate": (
            sum(bool(row["accepted_full_evidence_hit"]) for row in answerable_rows)
            / len(answerable_rows)
            if answerable_rows
            else 0.0
        ),
        "expected_page_hit_rate_at_k": (
            sum(bool(row["expected_page_hit_at_k"]) for row in page_rows) / len(page_rows)
            if page_rows
            else None
        ),
        "mrr_at_k": sum(reciprocal_ranks) / len(reciprocal_ranks) if reciprocal_ranks else 0.0,
        "answerable_acceptance_rate": (
            sum(not bool(row["abstained"]) for row in answerable_rows) / len(answerable_rows)
            if answerable_rows
            else 0.0
        ),
        "unanswerable_abstention_accuracy": (
            sum(bool(row["abstained"]) for row in unanswerable_rows) / len(unanswerable_rows)
            if unanswerable_rows
            else 0.0
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--k", type=int, default=5, help="Number of passages to retrieve (default: 5).")
    parser.add_argument("--document", type=Path, default=DEFAULT_DOCUMENT, help="Document to index for this eval run.")
    parser.add_argument("--source-name", help="Filename to show in citations (defaults to the local file name).")
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET, help="JSON question dataset to evaluate.")
    parser.add_argument("--json", action="store_true", help="Print machine-readable JSON results.")
    args = parser.parse_args()
    if args.k < 1:
        parser.error("--k must be at least 1")

    document_path = args.document.expanduser().resolve()
    dataset_path = args.dataset.expanduser().resolve()
    source_name = args.source_name or document_path.name
    client, collection = build_eval_collection(document_path, source_name)
    try:
        rows = [evaluate_case(collection, case, args.k) for case in load_eval_cases(dataset_path)]
    finally:
        client.clear_system_cache()

    report = {
        "dataset": str(dataset_path),
        "document": source_name,
        "index": f"isolated in-memory Chroma collection using {ONNXMiniLM_L6_V2.MODEL_NAME}",
        "k": args.k,
        "retrieval_max_distance": settings.retrieval_max_distance,
        "retrieval_strong_match_distance": settings.retrieval_strong_match_distance,
        "metrics": summarize(rows),
        "passed": all(bool(row["passed"]) for row in rows),
        "cases": rows,
    }
    if args.json:
        print(json.dumps(report, indent=2))
        if not report["passed"]:
            raise SystemExit(1)
        return

    metrics = report["metrics"]
    page_hit = metrics["expected_page_hit_rate_at_k"]
    page_hit_display = "n/a" if page_hit is None else f"{page_hit:.3f}"
    print("Knowledge Hub retrieval eval (local only; no model API calls)")
    print(
        f"Document: {source_name} | dataset: {dataset_path.name} | k={args.k} | "
        f"max distance={settings.retrieval_max_distance:.2f} | "
        f"strong match={settings.retrieval_strong_match_distance:.2f}"
    )
    print(
        "Metrics: "
        f"evidence recall@{args.k}={metrics['evidence_recall_at_k']:.3f}, "
        f"full evidence hit rate={metrics['full_evidence_hit_rate_at_k']:.3f}, "
        f"accepted full evidence={metrics['accepted_full_evidence_hit_rate']:.3f}, "
        f"expected page hit={page_hit_display}, "
        f"MRR@{args.k}={metrics['mrr_at_k']:.3f}, "
        f"answerable acceptance={metrics['answerable_acceptance_rate']:.3f}, "
        f"unanswerable abstention accuracy={metrics['unanswerable_abstention_accuracy']:.3f}"
    )
    for row in rows:
        state = "PASS" if row["passed"] else "REVIEW"
        distance = "n/a" if row["top_distance"] is None else f"{row['top_distance']:.3f}"
        evidence_recall = row["evidence_recall"]
        evidence = "n/a" if evidence_recall is None else f"{evidence_recall:.0%}"
        print(f"{state:6} {row['id']}: abstained={row['abstained']}, top_distance={distance}, evidence={evidence}")
        for result in row["results"][:2]:
            marker = "*" if result["evidence_match"] else " "
            page = f", page={result['page_number']}" if result["page_number"] else ""
            print(f"       {marker} {result['rank']}. {result['source']}{page} (distance={result['distance']:.3f})")
    if not report["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
