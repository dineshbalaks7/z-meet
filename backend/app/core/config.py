"""Validated configuration. Importing this module opens no external connections."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Z-Meet API"
    app_env: Literal["development", "test", "production"] = "development"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    cors_origins: list[str] = [
        "http://localhost:5000",
        "http://127.0.0.1:5000",
        "https://z-meet-sable.vercel.app",
    ]
    audio_storage_dir: Path = Path("storage/audio")
    recording_storage_dir: Path = Path("data/recordings")

    sarvam_api_key: SecretStr | None = None
    groq_api_key: SecretStr | None = None
    groq_model: str = "openai/gpt-oss-20b"
    llm_temperature: float = Field(default=0, ge=0, le=2)
    llm_max_retries: int = Field(default=2, ge=0, le=5)
    llm_timeout: float = Field(default=60, gt=0, le=300)
    llm_max_output_tokens: int = Field(default=4096, ge=512, le=65536)
    llm_reasoning_effort: Literal["low", "medium", "high"] | None = None
    llm_context_tokens: int = Field(default=131072, ge=4096)
    llm_request_token_limit: int = Field(default=8000, ge=2048)
    meeting_report_language: str = Field(default="en", min_length=2, max_length=40)
    meeting_timezone: str = "UTC"
    meeting_processing_poll_interval: float = Field(default=10, ge=5, le=120)
    meeting_processing_wait_timeout: float = Field(default=86400, ge=60)
    intelligence_storage_dir: Path = Path("data/intelligence")
    sarvam_batch_output_dir: Path = Path("data/transcripts")
    intelligence_chunk_tokens: int = Field(default=800, ge=128)
    intelligence_overlap_tokens: int = Field(default=60, ge=0)
    intelligence_concurrency: int = Field(default=1, ge=1, le=8)
    intelligence_quality_retries: int = Field(default=1, ge=0, le=2)
    intelligence_call_cache_enabled: bool = True
    intelligence_job_timeout: float = Field(default=1800, gt=0)
    database_url: SecretStr | None = None
    qdrant_url: str = ""
    qdrant_api_key: SecretStr | None = None
    gemini_api_key: SecretStr | None = None
    gemini_embedding_model: str = Field(default="gemini-embedding-001", min_length=1)
    embedding_dimension: int = Field(default=768, ge=128, le=3072)
    embedding_batch_size: int = Field(default=16, ge=1, le=100)
    embedding_timeout: float = Field(default=60, gt=0, le=300)
    embedding_max_retries: int = Field(default=2, ge=0, le=5)
    qdrant_collection: str = Field(default="zmeet_meeting_knowledge", pattern=r"^[a-zA-Z0-9_-]{1,100}$")
    rag_storage_dir: Path = Path("data/rag")
    rag_chunk_size_tokens: int = Field(default=400, ge=100, le=1600)
    rag_chunk_overlap_tokens: int = Field(default=60, ge=0)
    rag_vector_top_k: int = Field(default=15, ge=1, le=100)
    rag_keyword_top_k: int = Field(default=15, ge=1, le=100)
    rag_context_top_k: int = Field(default=5, ge=1, le=20)
    rag_rrf_k: int = Field(default=60, ge=1)
    rag_max_context_tokens: int = Field(default=4000, ge=256, le=16000)
    rag_cache_enabled: bool = True
    rag_cache_ttl_seconds: int = Field(default=3600, ge=1)
    rag_embedding_cache_ttl_seconds: int = Field(default=2592000, ge=1)
    rag_answer_language: str = Field(default="en", min_length=2, max_length=40)
    rag_neural_reranker_enabled: Literal[False] = False
    rag_auto_index_enabled: bool = False
    rag_job_timeout: float = Field(default=1800, gt=0)
    rag_min_cosine_similarity: float = Field(default=0.35, ge=0, le=1)
    rag_local_organization_id: str | None = None
    rag_local_project_ids: list[str] = Field(default_factory=list)
    rag_answer_max_output_tokens: int = Field(default=1500, ge=256, le=4000)

    @field_validator("rag_local_organization_id", mode="before")
    @classmethod
    def empty_local_organization(cls, value):
        return None if value == "" else value

    @field_validator("meeting_timezone")
    @classmethod
    def valid_meeting_timezone(cls, value):
        from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError):
            raise ValueError("MEETING_TIMEZONE must be a valid IANA timezone") from None
        return value

    @field_validator("groq_model", mode="before")
    @classmethod
    def default_groq_model(cls, value):
        return value.strip() if isinstance(value, str) and value.strip() else "openai/gpt-oss-20b"

    @model_validator(mode="after")
    def validate_intelligence_budget(self):
        if self.intelligence_overlap_tokens >= self.intelligence_chunk_tokens:
            raise ValueError("Transcript overlap must be smaller than chunk size")
        if self.llm_max_output_tokens + 2048 >= self.llm_context_tokens:
            raise ValueError("Reserve room for input in the LLM context window")
        if self.rag_chunk_overlap_tokens >= self.rag_chunk_size_tokens:
            raise ValueError("RAG overlap must be smaller than the chunk budget")
        return self

    def backend_path(self, path: Path) -> Path:
        return path if path.is_absolute() else BACKEND_DIR / path

    @property
    def intelligence_storage_path(self) -> Path:
        return self.backend_path(self.intelligence_storage_dir)

    @property
    def rag_storage_path(self) -> Path:
        return self.backend_path(self.rag_storage_dir)

    @property
    def transcript_storage_path(self) -> Path:
        return self.backend_path(self.sarvam_batch_output_dir)

    @property
    def recording_storage_path(self) -> Path:
        return self.backend_path(self.recording_storage_dir)

    @property
    def audio_storage_path(self) -> Path:
        path = self.audio_storage_dir
        return path if path.is_absolute() else BACKEND_DIR / path


@lru_cache
def get_settings() -> Settings:
    return Settings()
