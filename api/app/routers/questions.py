from fastapi import APIRouter, Depends

from ..schemas import QuestionRequest
from ..services import answer_generation, documents, retrieval, vector_store, workspaces

router = APIRouter()


@router.post("/questions/search", tags=["retrieval"])
def search_documents(
    request: QuestionRequest,
    workspace: workspaces.TemporaryWorkspace | None = Depends(workspaces.require_workspace),
) -> dict[str, object]:
    if retrieval.is_document_overview_question(request.question):
        results = retrieval.retrieve_document_overview(
            vector_store.get_collection(), workspace, question=request.question
        )
        interpreted_question = retrieval.correct_question_typos(request.question, results)
        results = retrieval.select_relevant_results(interpreted_question, results)
    else:
        interpreted_question, results = retrieval.retrieve_with_correction(request.question, request.limit, workspace)
    return {"question": request.question, "interpreted_question": interpreted_question, "results": results}


@router.post("/questions/answer", tags=["question answering"])
def answer_question(
    request: QuestionRequest,
    workspace: workspaces.TemporaryWorkspace | None = Depends(workspaces.require_workspace),
) -> dict[str, object]:
    # Combine Chroma's cosine distance with exact query-word support so generic
    # semantic neighbors are not presented as evidence for unrelated questions.
    if retrieval.is_document_overview_question(request.question):
        retrieved = retrieval.retrieve_document_overview(
            vector_store.get_collection(), workspace, question=request.question
        )
        interpreted_question = retrieval.correct_question_typos(request.question, retrieved)
        results = retrieval.select_relevant_results(interpreted_question, retrieved)
    else:
        interpreted_question, results = retrieval.retrieve_with_correction(request.question, request.limit, workspace)
    if not results:
        collection = vector_store.get_collection()
        if not documents.collection_has_documents(collection, workspace):
            return {
                "question": request.question,
                "answer": "This workspace has no searchable documents yet. Upload a PDF, DOCX, TXT, or Markdown file, then ask again.",
                "sources": [],
            }
        return {
            "question": request.question,
            "answer": "I couldn't find a reliable answer in your uploaded documents. Try different wording or add a document that covers this topic.",
            "sources": [],
        }

    source_sections = []
    sources = []
    for index, result in enumerate(results, start=1):
        label = f"S{index}"
        location = f"Page {result['page_number']}" if result["page_number"] else f"Passage {int(result['chunk_index']) + 1}"
        source_sections.append(f"[{label}] File: {result['source']} | {location}\n{result['text']}")
        sources.append({
            "label": label,
            "source": result["source"],
            "source_id": result["source_id"],
            "chunk_id": result["chunk_id"],
            "chunk_index": result["chunk_index"],
            "page_number": result["page_number"],
            "text": result["text"],
        })

    answer, quote_suggestions = answer_generation.generate_grounded_answer(interpreted_question, source_sections)
    quotes = answer_generation.validate_source_quotes(quote_suggestions, sources)
    if not quotes:
        quotes = answer_generation.extract_relevant_quotes(interpreted_question, answer, sources)
    if interpreted_question != request.question:
        answer = f'I understood your question as: "{interpreted_question}"\n\n{answer}'
    return {
        "question": request.question,
        "interpreted_question": interpreted_question,
        "answer": answer,
        "sources": quotes,
    }
