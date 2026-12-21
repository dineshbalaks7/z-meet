"""Shared report and structured LLM contracts. Null means unavailable, never guessed."""

from datetime import datetime, timezone
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.transcript import NormalizedTranscript


class StructuredModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class VerificationStatus(StrEnum):
    evidence_matched = "evidence_matched"
    unverified = "unverified"


class ConfirmationStatus(StrEnum):
    confirmed = "confirmed"
    proposed = "proposed"
    unconfirmed = "unconfirmed"


class Priority(StrEnum):
    low = "low"
    medium = "medium"
    high = "high"
    critical = "critical"


class Evidence(StructuredModel):
    segment_id: str
    quote: str = Field(min_length=1, description="Exact substring in the ORIGINAL language")
    speaker: str | None = None
    start_time: float | None = None
    end_time: float | None = None


class SupportedItem(StructuredModel):
    evidence: list[Evidence] = Field(default_factory=list)
    verification_status: VerificationStatus = VerificationStatus.unverified
    validation_notes: list[str] = Field(default_factory=list)


class MeetingSummary(SupportedItem):
    objective: str | None = None
    main_discussion_points: list[str] = Field(default_factory=list)
    important_outcomes: list[str] = Field(default_factory=list)
    overall_status: str | None = None


class MinutesOfMeeting(SupportedItem):
    title: str | None = None
    meeting_date: str | None = None
    duration_seconds: float | None = None
    started_at: str | None = None
    ended_at: str | None = None
    participants: list[str] = Field(default_factory=list)
    agenda: list[str] = Field(default_factory=list)
    discussion_topics: list[str] = Field(default_factory=list)
    decisions: list[str] = Field(default_factory=list, description="Final decision IDs; assigned by server")
    action_items: list[str] = Field(default_factory=list, description="Final action IDs; assigned by server")
    next_steps: list[str] = Field(default_factory=list)


class Requirement(SupportedItem):
    requirement_id: str = ""
    title: str
    description: str
    requirement_type: Literal["business", "functional", "non_functional"]
    requested_by: str | None = None
    priority: Priority | None = None
    acceptance_criteria: list[str] = Field(default_factory=list)
    dependencies: list[str] = Field(default_factory=list)
    start_time: float | None = None
    end_time: float | None = None
    confirmation_status: ConfirmationStatus = ConfirmationStatus.unconfirmed


class ActionItem(SupportedItem):
    action_id: str = ""
    title: str
    description: str
    assigned_to: str | None = None
    deadline: str | None = Field(default=None, description="Original stated deadline; do not resolve relative dates")
    priority: Priority | None = None
    dependencies: list[str] = Field(default_factory=list)
    status: Literal["open", "in_progress", "completed", "blocked", "unknown"] = "unknown"
    start_time: float | None = None
    end_time: float | None = None


class Decision(SupportedItem):
    decision_id: str = ""
    description: str
    decision_maker: str | None = None
    reason: str | None = None
    impact: str | None = None
    timestamp: float | None = None
    confirmation_status: ConfirmationStatus = ConfirmationStatus.unconfirmed


class Risk(SupportedItem):
    risk_id: str = ""
    description: str
    category: Literal["technical", "business", "delivery", "dependency", "access", "resource", "unclear_requirement", "deadline"]
    severity: Priority | None = None
    suggested_mitigation: str | None = None
    mitigation_source: Literal["meeting", "ai_generated"] = "ai_generated"


class Commitment(SupportedItem):
    commitment_id: str = ""
    person: str | None = None
    commitment: str
    expected_completion_date: str | None = None
    related_requirement_ids: list[str] = Field(default_factory=list)
    related_action_ids: list[str] = Field(default_factory=list)
    timestamp: float | None = None


class UnansweredQuestion(SupportedItem):
    question_id: str = ""
    question: str
    raised_by: str | None = None
    related_topic: str | None = None
    suggested_follow_up: str | None = None
    follow_up_source: Literal["ai_generated"] = "ai_generated"


class RequirementAmbiguity(SupportedItem):
    ambiguity_id: str = ""
    description: str
    related_requirement_ids: list[str] = Field(default_factory=list)
    clarification_question: str
    clarification_source: Literal["ai_generated"] = "ai_generated"


class FollowUpRecommendation(StructuredModel):
    recommendation_id: str = ""
    recommendation: str
    related_item_ids: list[str] = Field(default_factory=list)
    source: Literal["ai_generated"] = "ai_generated"


class ExtractionBundle(StructuredModel):
    summary: MeetingSummary = Field(default_factory=MeetingSummary)
    minutes: MinutesOfMeeting = Field(default_factory=MinutesOfMeeting)
    requirements: list[Requirement] = Field(default_factory=list)
    action_items: list[ActionItem] = Field(default_factory=list)
    decisions: list[Decision] = Field(default_factory=list)
    decision_proposals: list[Decision] = Field(default_factory=list)
    risks: list[Risk] = Field(default_factory=list)
    commitments: list[Commitment] = Field(default_factory=list)
    unanswered_questions: list[UnansweredQuestion] = Field(default_factory=list)
    ambiguities: list[RequirementAmbiguity] = Field(default_factory=list)


class ReviewFinding(StructuredModel):
    item_ref: str = Field(description="Exact review reference, e.g. action_items:0 or summary")
    supported: bool
    unsupported_fields: list[str] = Field(default_factory=list)
    reason: str = ""


class QualityReview(StructuredModel):
    findings: list[ReviewFinding] = Field(default_factory=list)


class Conflict(SupportedItem):
    description: str
    related_item_ids: list[str] = Field(default_factory=list)
    resolution: Literal["unresolved"] = "unresolved"


class ItemResolution(StructuredModel):
    item_id: str
    evidence: list[Evidence] = Field(description="Exact original quotes that explicitly answer the question or resolve the ambiguity")


class Reconciliation(StructuredModel):
    duplicate_groups: list[list[str]] = Field(default_factory=list)
    conflicts: list[Conflict] = Field(default_factory=list)
    resolutions: list[ItemResolution] = Field(default_factory=list)


class RecommendationTranslation(StructuredModel):
    recommendations: list[FollowUpRecommendation]


class Narrative(StructuredModel):
    summary: MeetingSummary
    minutes: MinutesOfMeeting


class ProcessingMetrics(StructuredModel):
    model: str
    duration_seconds: float = 0
    llm_duration_seconds: float = 0
    llm_calls: int = 0
    llm_cache_hits: int = 0
    retries: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    usage_complete: bool = True
    chunks: int = 0
    quality_retries: int = 0
    discarded_items: int = 0
    token_accounting: str = "utf8_upper_bound"


class MeetingIntelligenceReport(ExtractionBundle):
    bot_id: str
    generated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    report_language: str = "en"
    transcript: NormalizedTranscript
    follow_up_recommendations: list[FollowUpRecommendation] = Field(default_factory=list)
    conflicts: list[Conflict] = Field(default_factory=list)
    metrics: ProcessingMetrics
    warnings: list[str] = Field(default_factory=list)


class JobStatus(StrEnum):
    pending = "pending"
    processing = "processing"
    completed = "completed"
    failed = "failed"


class IntelligenceJob(StructuredModel):
    bot_id: str
    status: JobStatus = JobStatus.pending
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    error: str | None = None
