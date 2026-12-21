"""RAG wire contracts, source provenance and trusted server-side retrieval scope."""

from datetime import date, datetime, timezone
from enum import StrEnum
from typing import Literal
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from app.schemas.meeting_intelligence import Evidence, JobStatus, StructuredModel

NO_EVIDENCE = "The available meeting records do not contain sufficient information to answer this question."


class SourceType(StrEnum):
    transcript = "transcript"
    summary = "summary"
    requirement = "requirement"
    action_item = "action_item"
    decision = "decision"
    decision_proposal = "decision_proposal"
    risk = "risk"
    commitment = "commitment"
    unanswered_question = "unanswered_question"
    ambiguity = "ambiguity"


class MeetingMetadata(StructuredModel):
    meeting_id: str = Field(max_length=200)
    bot_id: str
    organization_id: str | None = Field(default=None, max_length=200)
    project_id: str | None = Field(default=None, max_length=200)
    meeting_title: str | None = Field(default=None, max_length=500)
    meeting_date: date | None = None
    started_at: datetime | None = None
    ended_at: datetime | None = None
    duration_seconds: float | None = None
    meeting_timezone: str | None = None
    language: str | None = Field(default=None, max_length=40)


class AccessScope(StructuredModel):
    """Created by server code, never accepted from an HTTP request body."""
    principal_id: str = "local-user"
    organization_id: str | None = None
    project_ids: list[str] = Field(default_factory=list)


class RagFilters(StructuredModel):
    organization_id: str | None = Field(default=None, max_length=200)
    project_id: str | None = Field(default=None, max_length=200)
    meeting_ids: list[str] = Field(default_factory=list, max_length=100)
    bot_ids: list[UUID] = Field(default_factory=list, max_length=100)
    date_from: date | None = None
    date_to: date | None = None
    speakers: list[str] = Field(default_factory=list, max_length=30)
    language: str | None = Field(default=None, max_length=40)
    source_types: list[SourceType] = Field(default_factory=list, max_length=20)
    requirement_id: str | None = Field(default=None, max_length=200)
    action_item_id: str | None = Field(default=None, max_length=200)
    latest_meeting: bool = False

    @model_validator(mode="after")
    def valid_range(self):
        if self.date_from and self.date_to and self.date_from > self.date_to:
            raise ValueError("date_from must precede date_to")
        for value in self.meeting_ids + self.speakers:
            if not value.strip() or len(value) > 200:
                raise ValueError("Invalid filter value")
        return self


class SearchRequest(StructuredModel):
    question: str = Field(min_length=1, max_length=2000)
    filters: RagFilters = Field(default_factory=RagFilters)
    limit: int = Field(default=15, ge=1, le=50)

    @field_validator("question")
    @classmethod
    def meaningful_question(cls, value):
        if not value.strip():
            raise ValueError("Question is empty")
        if len(value.encode("utf-8")) > 2000:
            raise ValueError("Question exceeds the hosted embedding input budget")
        return value


class AskRequest(SearchRequest):
    answer_language: str | None = Field(default=None, min_length=2, max_length=40)


class IndexRequest(StructuredModel):
    force: bool = False


class KnowledgeChunk(MeetingMetadata):
    chunk_id: str
    source_type: SourceType
    source_item_id: str | None = None
    content: str
    content_hash: str
    speakers: list[str] = Field(default_factory=list)
    start_time: float | None = None
    end_time: float | None = None
    segment_ids: list[str] = Field(default_factory=list)
    evidence: list[Evidence] = Field(default_factory=list)
    confirmation_status: str | None = None
    verification_status: str | None = None
    embedding_model: str = "gemini-embedding-001"
    embedding_dimension: int = 768
    index_version: str = "1"
    revision: str = ""


class SearchHit(StructuredModel):
    chunk: KnowledgeChunk
    semantic_score: float | None = None
    keyword_score: float | None = None
    rrf_score: float = 0


class RagMetrics(StructuredModel):
    qdrant_api_calls: int = 0
    embedding_api_calls: int = 0
    embedding_duration_seconds: float = 0
    embedding_cache_hits: int = 0
    embedding_cache_misses: int = 0
    embedding_input_tokens: int = 0
    embedding_usage_available: bool = False
    semantic_latency_seconds: float = 0
    keyword_latency_seconds: float = 0
    rrf_latency_seconds: float = 0
    llm_latency_seconds: float = 0
    total_seconds: float = 0
    llm_api_calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    usage_complete: bool = True
    retrieval_cache_hit: bool = False
    answer_cache_hit: bool = False


class RagCitation(StructuredModel):
    chunk_id: str
    meeting_id: str
    bot_id: str
    meeting_title: str | None = None
    meeting_date: date | None = None
    speaker: str | None = None
    start_time: float | None = None
    end_time: float | None = None
    segment_ids: list[str]
    evidence: str
    source_type: SourceType


class AnswerClaim(StructuredModel):
    text: str
    citations: list[RagCitation] = Field(default_factory=list)


class GeneratedAnswer(StructuredModel):
    claims: list[AnswerClaim] = Field(default_factory=list)
    sufficient: bool = False


class DraftCitation(StructuredModel):
    chunk_id: str
    segment_id: str
    evidence: str


class DraftClaim(StructuredModel):
    text: str
    citations: list[DraftCitation]


class DraftAnswer(StructuredModel):
    """Small generation contract; source metadata is supplied by the server."""
    sufficient: bool
    claims: list[DraftClaim]


class RagAnswer(StructuredModel):
    answer: str = NO_EVIDENCE
    citations: list[RagCitation] = Field(default_factory=list)
    claims: list[AnswerClaim] = Field(default_factory=list)
    status: Literal["answered", "insufficient_evidence"] = "insufficient_evidence"
    verification_status: Literal["citation_matched", "unverified"] = "unverified"
    warnings: list[str] = Field(default_factory=list)
    knowledge_version: str = ""
    metrics: RagMetrics = Field(default_factory=RagMetrics)


class SearchResponse(StructuredModel):
    results: list[SearchHit] = Field(default_factory=list)
    knowledge_version: str
    metrics: RagMetrics
    warnings: list[str] = Field(default_factory=list)


class IndexJob(StructuredModel):
    bot_id: str
    status: JobStatus = JobStatus.pending
    indexed_chunks: int = 0
    metrics: RagMetrics = Field(default_factory=RagMetrics)
    error: str | None = None
    warnings: list[str] = Field(default_factory=list)
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    metadata: MeetingMetadata | None = None
