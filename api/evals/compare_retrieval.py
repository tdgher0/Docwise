"""Compare dense, BM25, and rank-fused retrieval on a public holdout set."""

import argparse
import json
import math
import re
from collections import Counter
from pathlib import Path

import chromadb
from chromadb.utils.embedding_functions import ONNXMiniLM_L6_V2

from app.services.documents import extract_pages, split_text
from app.services.retrieval import (
    correct_question_typos,
    is_document_overview_question,
    retrieve_document_overview,
    retrieve_from_collection,
    select_relevant_results,
)

API_DIR = Path(__file__).resolve().parents[1]
FIXTURES_DIR = API_DIR / "evals" / "fixtures"
DEFAULT_DATASET = API_DIR / "evals" / "datasets" / "retrieval_holdout.json"
DEFAULT_REPORT = API_DIR / "evals" / "reports" / "retrieval-comparison-latest.json"
TOKEN_PATTERN = re.compile(r"[a-z0-9]+")


def tokenize(text: str) -> list[str]:
    return TOKEN_PATTERN.findall(text.casefold())


def load_cases(dataset_path: Path) -> list[dict[str, object]]:
    cases = json.loads(dataset_path.read_text(encoding="utf-8"))
    if not isinstance(cases, list) or not cases:
        raise ValueError("The retrieval comparison dataset must contain at least one case.")
    return cases


def index_fixtures():
    client = chromadb.EphemeralClient()
    collection = client.create_collection(
        name="docwise_retrieval_comparison",
        metadata={
            "hnsw:space": "cosine",
            "embedding_provider": "local",
            "embedding_model": ONNXMiniLM_L6_V2.MODEL_NAME,
        },
        embedding_function=ONNXMiniLM_L6_V2(),
    )
    rows = []
    fixture_paths = [API_DIR / "sample_data" / "sample_company_handbook.txt"]
    fixture_paths.extend(sorted(
        path for pattern in ("*.txt", "*.docx")
        for path in FIXTURES_DIR.glob(pattern)
    ))
    for path in fixture_paths:
        source_id = path.stem
        chunks = [
            (chunk, page)
            for text, page in extract_pages(path.name, path.read_bytes())
            for chunk in split_text(text)
        ]
        for index, (chunk, page) in enumerate(chunks):
            rows.append({
                "chunk_id": f"{source_id}:{index}",
                "text": chunk,
                "filename": path.name,
                "source_id": source_id,
                "chunk_index": index,
                "page_number": page,
            })
    if not rows:
        raise ValueError(f"No text fixtures found in {FIXTURES_DIR}")
    collection.add(
        ids=[row["chunk_id"] for row in rows],
        documents=[row["text"] for row in rows],
        metadatas=[{key: row[key] for key in ("filename", "source_id", "chunk_index", "page_number") if row[key] is not None} for row in rows],
    )
    return client, collection


def bm25_rank(question: str, documents: list[dict[str, object]], limit: int, *, k1: float = 1.5, b: float = 0.75) -> list[dict[str, object]]:
    """Rank passages with BM25 using a transparent, dependency-free implementation."""
    query_terms = set(tokenize(question))
    if not query_terms or not documents:
        return []
    tokenized = [tokenize(str(row["text"])) for row in documents]
    average_length = sum(map(len, tokenized)) / len(tokenized) or 1
    document_frequency = Counter(term for terms in tokenized for term in set(terms))
    ranked = []
    for row, terms in zip(documents, tokenized, strict=True):
        frequencies = Counter(terms)
        score = 0.0
        for term in query_terms:
            frequency = frequencies[term]
            if not frequency:
                continue
            idf = math.log(1 + (len(documents) - document_frequency[term] + 0.5) / (document_frequency[term] + 0.5))
            denominator = frequency + k1 * (1 - b + b * len(terms) / average_length)
            score += idf * frequency * (k1 + 1) / denominator
        if score > 0:
            ranked.append(({**row, "rank_score": score}, score))
    ranked.sort(key=lambda item: item[1], reverse=True)
    return [row for row, _ in ranked[:limit]]


def reciprocal_rank_fusion(*rankings: list[dict[str, object]], limit: int, rrf_k: int = 60) -> list[dict[str, object]]:
    scores: dict[str, float] = {}
    rows: dict[str, dict[str, object]] = {}
    for ranking in rankings:
        for rank, row in enumerate(ranking, start=1):
            key = str(row["chunk_id"])
            rows[key] = row
            scores[key] = scores.get(key, 0.0) + 1 / (rrf_k + rank)
    ordered = sorted(scores, key=scores.get, reverse=True)
    return [{**rows[key], "rank_score": scores[key]} for key in ordered[:limit]]


def is_relevant(row: dict[str, object], case: dict[str, object]) -> bool:
    expected_source = case.get("expected_source")
    expected_evidence = [str(value).casefold() for value in case.get("expected_evidence", [])]
    if expected_source is None and not expected_evidence:
        return False
    source_match = expected_source is None or row["source"] == expected_source
    evidence_match = not expected_evidence or any(term in str(row["text"]).casefold() for term in expected_evidence)
    return source_match and evidence_match


def score_ranking(
    ranking: list[dict[str, object]],
    case: dict[str, object],
    k: int,
    total_relevant_count: int,
) -> dict[str, object]:
    top = ranking[:k]
    expected = [str(value).casefold() for value in case.get("expected_evidence", [])]
    joined = "\n".join(str(row["text"]).casefold() for row in top)
    found = [phrase for phrase in expected if phrase in joined]
    relevant_ranks = [rank for rank, row in enumerate(top, start=1) if is_relevant(row, case)]
    dcg = sum((1 / math.log2(rank + 1)) for rank in relevant_ranks)
    ideal_count = min(total_relevant_count, len(top))
    ideal_dcg = sum(1 / math.log2(rank + 1) for rank in range(1, ideal_count + 1))
    return {
        "recall": len(found) / len(expected) if expected else None,
        "hit": bool(relevant_ranks),
        "reciprocal_rank": 1 / relevant_ranks[0] if relevant_ranks else 0.0,
        "ndcg": dcg / ideal_dcg if ideal_dcg else 0.0,
        "found": found,
        "top_source": top[0]["source"] if top else None,
    }


def summarize_rows(rows: list[dict[str, object]]) -> dict[str, object]:
    answerable = [row for row in rows if row["answerable"]]
    return {
        "answerable_cases": len(answerable),
        "evidence_recall_macro_at_k": sum(float(row["recall"] or 0) for row in answerable) / len(answerable) if answerable else None,
        "hit_rate_at_k": sum(bool(row["hit"]) for row in answerable) / len(answerable) if answerable else None,
        "mrr_at_k": sum(float(row["reciprocal_rank"]) for row in answerable) / len(answerable) if answerable else None,
        "ndcg_at_k": sum(float(row["ndcg"]) for row in answerable) / len(answerable) if answerable else None,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--k", type=int, default=5)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--output", type=Path, default=DEFAULT_REPORT, help="Save the full comparison report here.")
    args = parser.parse_args()
    if args.k < 1:
        parser.error("--k must be at least 1")
    cases = load_cases(args.dataset.expanduser().resolve())
    client, collection = index_fixtures()
    all_rows = collection.get(include=["documents", "metadatas"])
    corpus = [
        {
            "chunk_id": chunk_id,
            "text": text,
            "source": metadata.get("filename", "Unknown source"),
            "source_id": metadata.get("source_id", ""),
            "chunk_index": metadata.get("chunk_index", 0),
            "page_number": metadata.get("page_number"),
        }
        for chunk_id, text, metadata in zip(
            all_rows.get("ids") or [],
            all_rows.get("documents") or [],
            all_rows.get("metadatas") or [],
            strict=False,
        )
    ]
    strategies = {name: [] for name in ("docwise_route", "dense", "bm25", "hybrid_rrf")}
    try:
        for case in cases:
            question = str(case["question"])
            dense = retrieve_from_collection(collection, question, args.k, embedding_provider="local")
            lexical = bm25_rank(question, corpus, args.k)
            hybrid = reciprocal_rank_fusion(dense, lexical, limit=args.k)
            if is_document_overview_question(question):
                overview = retrieve_document_overview(collection, question=question)
                interpreted_question = correct_question_typos(question, overview)
                docwise_route = select_relevant_results(interpreted_question, overview)
                if not docwise_route and interpreted_question == question:
                    interpreted_question = correct_question_typos(question, dense)
                    if interpreted_question != question:
                        corrected_dense = retrieve_from_collection(
                            collection, interpreted_question, args.k, embedding_provider="local"
                        )
                        docwise_route = select_relevant_results(interpreted_question, corrected_dense)
            else:
                interpreted_question = question
                docwise_route = select_relevant_results(question, dense)
                if not docwise_route:
                    interpreted_question = correct_question_typos(question, dense)
                    if interpreted_question != question:
                        corrected_dense = retrieve_from_collection(
                            collection, interpreted_question, args.k, embedding_provider="local"
                        )
                        docwise_route = select_relevant_results(interpreted_question, corrected_dense)
            for name, ranking in (
                ("docwise_route", docwise_route),
                ("dense", dense),
                ("bm25", lexical),
                ("hybrid_rrf", hybrid),
            ):
                total_relevant = sum(is_relevant(row, case) for row in corpus)
                score = score_ranking(ranking, case, args.k, total_relevant)
                strategies[name].append({
                    "id": case["id"],
                    "category": case.get("category", "unspecified"),
                    "answerable": case["answerable"],
                    **score,
                })
    finally:
        client.clear_system_cache()

    summary = {name: summarize_rows(rows) for name, rows in strategies.items()}
    categories = sorted({str(case.get("category", "unspecified")) for case in cases})
    summary_by_category = {
        category: {
            name: summarize_rows([row for row in rows if row["category"] == category])
            for name, rows in strategies.items()
        }
        for category in categories
    }
    report = {
        "dataset": str(args.dataset.expanduser().resolve()),
        "embedding_model": ONNXMiniLM_L6_V2.MODEL_NAME,
        "k": args.k,
        "metrics_note": "Ranking comparison only. Unanswerable cases are excluded; no strategy-specific abstention threshold is tuned here.",
        "summary": summary,
        "summary_by_category": summary_by_category,
        "cases": strategies,
    }
    output_path = args.output.expanduser().resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(f"Retrieval strategy comparison | {len(cases)} cases | k={args.k} | embedding={report['embedding_model']}")
        print("Strategy     Evidence recall    Hit rate    MRR      nDCG")
        for name, metrics in summary.items():
            print(f"{name:12} {metrics['evidence_recall_macro_at_k']:>8.3f}          {metrics['hit_rate_at_k']:>5.3f}    {metrics['mrr_at_k']:>5.3f}    {metrics['ndcg_at_k']:>5.3f}")
        print(f"Full report: {output_path}")
    if not any(row["answerable"] for row in cases):
        raise SystemExit("The dataset needs answerable cases to compare ranking metrics.")
    answerable_ids = {str(case["id"]) for case in cases if case["answerable"]}
    route_failures = [
        row["id"]
        for row in strategies["docwise_route"]
        if row["id"] in answerable_ids and (not row["hit"] or float(row["recall"] or 0) < 1.0)
    ]
    if route_failures:
        raise SystemExit(
            "Docwise application route failed its answerable evidence checks: "
            + ", ".join(str(case_id) for case_id in route_failures)
        )


if __name__ == "__main__":
    main()
