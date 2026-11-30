from fastapi import APIRouter

from ..settings import settings

router = APIRouter()


@router.get("/health", tags=["operations"])
def health() -> dict[str, str]:
    """Report whether the API process is running."""
    return {"status": "ok"}


@router.get("/config", tags=["operations"])
def public_config() -> dict[str, object]:
    """Expose safe UI feature flags and public upload limits, never secrets."""
    return {
        "read_only_demo": settings.demo_read_only,
        "temporary_workspaces_enabled": settings.temporary_workspaces_enabled,
        "max_documents_per_workspace": settings.max_documents_per_workspace,
        "max_upload_bytes": settings.max_upload_bytes,
        "max_workspace_storage_bytes": settings.max_workspace_storage_bytes,
        "max_document_pages": settings.max_document_pages,
        "max_document_characters": settings.max_document_characters,
        "workspace_idle_seconds": settings.workspace_idle_seconds,
        "embedding_provider": "local" if settings.demo_read_only or settings.temporary_workspaces_enabled else settings.embedding_provider,
        "embedding_model": "all-MiniLM-L6-v2" if settings.demo_read_only or settings.temporary_workspaces_enabled or settings.embedding_provider == "local" else settings.embedding_model,
        "chat_provider": settings.chat_provider,
        "chat_model": settings.gemini_model if settings.chat_provider == "gemini" else settings.chat_model,
        "allowed_extensions": [".pdf", ".docx", ".txt", ".md"],
    }
