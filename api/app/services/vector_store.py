from functools import lru_cache
from pathlib import Path

import chromadb
from chromadb.utils.embedding_functions import ONNXMiniLM_L6_V2
from fastapi import HTTPException
from langchain_openai import OpenAIEmbeddings

from ..settings import settings


@lru_cache(maxsize=1)
def get_collection():
    storage = Path(settings.chroma_path)
    storage.mkdir(parents=True, exist_ok=True)
    client = chromadb.PersistentClient(path=str(storage))
    if settings.demo_read_only or settings.temporary_workspaces_enabled:
        return client.get_or_create_collection(
            name="enterprise_knowledge_public_local",
            metadata={
                "hnsw:space": "cosine",
                "embedding_provider": "local",
                "embedding_model": ONNXMiniLM_L6_V2.MODEL_NAME,
                "public_demo": True,
            },
            # Embed explicitly so legacy Chroma collections remain compatible.
            embedding_function=None,
        )
    if settings.embedding_provider == "openai":
        model_slug = settings.embedding_model.replace("-", "_").replace(".", "_")
        return client.get_or_create_collection(
            name=f"enterprise_knowledge_openai_{model_slug}",
            metadata={"hnsw:space": "cosine", "embedding_provider": "openai", "embedding_model": settings.embedding_model},
            embedding_function=None,
        )
    return client.get_or_create_collection(
        name="enterprise_knowledge_local",
        metadata={
            "hnsw:space": "cosine",
            "embedding_provider": "local",
            "embedding_model": ONNXMiniLM_L6_V2.MODEL_NAME,
        },
        # Older collections may have Chroma's default embedding function saved.
        # Passing None lets us open them and provide vectors explicitly.
        embedding_function=None,
    )


@lru_cache(maxsize=1)
def get_local_embedder() -> ONNXMiniLM_L6_V2:
    return ONNXMiniLM_L6_V2()


def embed_documents(texts: list[str], provider: str | None = None) -> list[list[float]]:
    """Create vectors explicitly for both Chroma writes and searches."""
    selected_provider = provider or (
        "local" if settings.demo_read_only or settings.temporary_workspaces_enabled else settings.embedding_provider
    )
    if selected_provider == "local":
        vectors = get_local_embedder()(texts)
        if hasattr(vectors, "tolist"):
            vectors = vectors.tolist()
        return [[float(value) for value in vector] for vector in vectors]
    return get_langchain_embedder().embed_documents(texts)


@lru_cache(maxsize=1)
def get_langchain_embedder() -> OpenAIEmbeddings:
    if not settings.openai_api_key:
        raise HTTPException(status_code=503, detail="Add OPENAI_API_KEY to api/.env before selecting OpenAI embeddings.")
    return OpenAIEmbeddings(model=settings.embedding_model, api_key=settings.openai_api_key)
