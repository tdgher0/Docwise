from typing import Literal

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    environment: Literal["development", "test", "production"] = "development"
    allowed_origins: str = "http://localhost:3000,http://localhost:3001,http://127.0.0.1:3000,http://127.0.0.1:3001"
    allowed_hosts: str = "localhost,127.0.0.1,testserver"
    chroma_path: str = "./data/chroma"
    uploads_path: str = "./data/uploads"
    max_upload_bytes: int = 5 * 1024 * 1024
    max_documents_per_workspace: int = 3
    max_workspace_storage_bytes: int = 15 * 1024 * 1024
    max_document_pages: int = 40
    max_document_characters: int = 250_000
    max_document_chunks: int = 300
    max_active_workspaces: int = 5
    workspace_idle_seconds: int = 600
    workspace_cleanup_interval_seconds: int = 30
    workspace_upload_limit_per_window: int = 5
    chunk_size: int = 1000
    chunk_overlap: int = 150
    retrieval_max_distance: float = 0.75
    retrieval_strong_match_distance: float = 0.55
    demo_read_only: bool = False
    temporary_workspaces_enabled: bool = False
    demo_question_limit_per_window: int = 20
    demo_question_window_seconds: int = 600
    demo_question_daily_limit: int = 100
    chat_provider: Literal["ollama", "openai", "gemini"] = "gemini"
    ollama_base_url: str = "http://localhost:11434"
    openai_api_key: str | None = None
    gemini_api_key: str | None = None
    gemini_model: str = "gemini-3.5-flash-lite"
    chat_model: str = "qwen3:4b"
    embedding_provider: Literal["local", "openai"] = "local"
    embedding_model: str = "text-embedding-3-small"

    @field_validator("allowed_origins", "allowed_hosts")
    @classmethod
    def validate_csv_allowlist(cls, value: str) -> str:
        entries = [entry.strip() for entry in value.split(",") if entry.strip()]
        if not entries or "*" in entries:
            raise ValueError("must contain an explicit comma-separated allowlist; wildcards are not allowed")
        return ",".join(entries)

    @model_validator(mode="after")
    def validate_limits_and_production_profile(self) -> "Settings":
        if self.max_upload_bytes <= 0:
            raise ValueError("MAX_UPLOAD_BYTES must be positive")
        if self.chunk_size <= 0 or not 0 <= self.chunk_overlap < self.chunk_size:
            raise ValueError("CHUNK_OVERLAP must be non-negative and smaller than CHUNK_SIZE")
        if self.demo_question_limit_per_window <= 0 or self.demo_question_window_seconds <= 0:
            raise ValueError("Demo per-window limits must be positive")
        if self.demo_question_daily_limit <= 0:
            raise ValueError("DEMO_QUESTION_DAILY_LIMIT must be positive")
        if min(self.max_documents_per_workspace, self.max_workspace_storage_bytes,
               self.max_document_pages, self.max_document_characters,
               self.max_document_chunks, self.max_active_workspaces,
               self.workspace_idle_seconds, self.workspace_cleanup_interval_seconds,
               self.workspace_upload_limit_per_window) <= 0:
            raise ValueError("Workspace and document limits must be positive")
        if self.max_upload_bytes > self.max_workspace_storage_bytes:
            raise ValueError("MAX_UPLOAD_BYTES cannot exceed MAX_WORKSPACE_STORAGE_BYTES")
        if self.environment == "production":
            if any(not origin.startswith("https://") for origin in self.allowed_origin_list):
                raise ValueError("Production ALLOWED_ORIGINS must contain only HTTPS origins")
            if any("replace-with-your-vercel-domain" in origin for origin in self.allowed_origin_list):
                raise ValueError("Replace the ALLOWED_ORIGINS placeholder with your deployed frontend origin")
            if any(host in {"localhost", "127.0.0.1", "testserver"} for host in self.allowed_host_list):
                raise ValueError("Production ALLOWED_HOSTS must not include development hostnames")
            if self.demo_read_only == self.temporary_workspaces_enabled:
                raise ValueError("Production must enable exactly one mode: read-only demo or temporary workspaces")
            if self.chat_provider != "gemini":
                raise ValueError("This free portfolio deployment supports only CHAT_PROVIDER=gemini")
            if not self.gemini_api_key:
                raise ValueError("GEMINI_API_KEY is required in production")
        return self

    @property
    def allowed_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.allowed_origins.split(",") if origin.strip()]

    @property
    def allowed_host_list(self) -> list[str]:
        return [host.strip() for host in self.allowed_hosts.split(",") if host.strip()]


settings = Settings()
