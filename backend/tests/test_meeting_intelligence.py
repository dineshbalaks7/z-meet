"""Offline integration tests: no hosted API, recordings or real meeting data required."""

import asyncio
import json
from collections import Counter
from uuid import uuid4

import pytest

from app.agents.validation_agent import apply_review, validate_evidence
from app.api.v1.endpoints.meeting_intelligence import get_intelligence_service
from app.core.config import Settings
from app.llm.groq_service import LLMServiceError
from app.repositories.meeting_intelligence_repository import MeetingIntelligenceRepository, TranscriptRepository
from app.schemas.meeting_intelligence import (
    ActionItem, Commitment, ConfirmationStatus, Decision, Evidence, ExtractionBundle,
    ItemResolution, JobStatus, MeetingSummary, MinutesOfMeeting, Narrative,
    ProcessingMetrics, QualityReview, Reconciliation, Requirement, ReviewFinding,
    UnansweredQuestion,
)
from app.services.meeting_intelligence_service import MeetingIntelligenceService
from app.services.transcript_preprocessing_service import TranscriptPreprocessingService, token_bound
from app.workflows.meeting_workflow import MeetingWorkflow


def sarvam(*texts):
    return {
        "transcript": "\n".join(texts), "language_code": "ta-IN",
        "diarized_transcript": {"entries": [
            {"transcript": text, "speaker_id": str(index % 2),
             "start_time_seconds": index * 10.0, "end_time_seconds": index * 10.0 + 5}
            for index, text in enumerate(texts)
        ]},
    }


def evidence(segment):
    return Evidence(
        segment_id=segment["segment_id"], quote=segment["text"], speaker=segment["speaker"],
        start_time=segment["start_time"], end_time=segment["end_time"],
    )


class FakeLLM:
    def __init__(self, invalid_first=False, delay=0, failure=False):
        self.metrics = ProcessingMetrics(model="offline-test")
        self.extractions = Counter()
        self.invalid_first, self.delay, self.failure = invalid_first, delay, failure

    async def generate(self, schema, system, payload):
        await asyncio.sleep(self.delay)
        self.metrics.llm_calls += 1
        if self.failure:
            raise LLMServiceError("Groq request timed out or was rate limited; retry later")
        if schema is ExtractionBundle:
            segment = payload["segments"][0]
            self.extractions[segment["segment_id"]] += 1
            source = evidence(segment)
            bad = self.invalid_first and self.extractions[segment["segment_id"]] == 1
            quote = source.model_copy(update={"quote": "invented evidence"}) if bad else source
            text = segment["text"]
            return ExtractionBundle(
                summary=MeetingSummary(objective="Discuss delivery", evidence=[source]),
                minutes=MinutesOfMeeting(discussion_topics=["Delivery"], evidence=[source]),
                requirements=[Requirement(
                    title="Dashboard", description="Implement the dashboard", requirement_type="functional",
                    confirmation_status=ConfirmationStatus.confirmed, evidence=[quote],
                )],
                action_items=[ActionItem(title="Deliver dashboard", description="Deliver the dashboard", evidence=[source])],
                unanswered_questions=[UnansweredQuestion(question="What is the deadline?", evidence=[source])] if "?" in text else [],
            )
        if schema is QualityReview:
            return QualityReview(findings=[ReviewFinding(item_ref=ref, supported=True) for ref in payload["items"]])
        if schema is Narrative:
            return Narrative.model_validate(payload["notes"][0])
        if schema is Reconciliation:
            resolutions = []
            if payload.get("segments"):
                answer = next((segment for segment in payload["segments"] if "Friday" in segment["text"]), None)
                if answer:
                    resolutions = [ItemResolution(item_id=record["id"], evidence=[evidence(answer)]) for record in payload["records"] if record["section"] == "unanswered_questions"]
            return Reconciliation(resolutions=resolutions)
        raise AssertionError(f"Unexpected schema: {schema}")


@pytest.fixture
def settings(tmp_path):
    return Settings(
        _env_file=None, groq_api_key=None, app_env="test",
        intelligence_storage_dir=tmp_path / "intelligence",
        sarvam_batch_output_dir=tmp_path / "transcripts",
    )


def test_actual_sarvam_shape_multilingual_stable_and_lossless():
    raw = sarvam("நாளைக்குள் API முடிக்கிறேன்.", "मैं शुक्रवार तक पूरा करूँगा।", "   ")
    original = json.dumps(raw, ensure_ascii=False)
    service = TranscriptPreprocessingService()
    normalized = service.normalize(raw)
    assert len(normalized.segments) == 2
    assert normalized.segments[0].speaker == "Speaker 0"
    assert normalized.segments[1].start_time == 10
    assert normalized.original_transcript == raw
    assert json.dumps(raw, ensure_ascii=False) == original
    assert [s.segment_id for s in normalized.segments] == [s.segment_id for s in service.normalize(raw).segments]


def test_plain_transcript_missing_labels_and_bad_times():
    service = TranscriptPreprocessingService()
    normalized = service.normalize({"transcript": "One line\n\nSecond line", "timestamps": None})
    assert len(normalized.segments) == 2
    assert normalized.segments[0].speaker is None
    assert normalized.segments[0].start_time is None
    raw = sarvam("text")
    entry = raw["diarized_transcript"]["entries"][0]
    entry.update(start_time_seconds=50, end_time_seconds=4)
    normalized = service.normalize(raw)
    assert normalized.segments[0].start_time is None
    assert normalized.warnings
    with pytest.raises(ValueError):
        service.normalize({"transcript": "   "})


def test_long_turn_chunking_preserves_all_text_and_source_identity():
    service = TranscriptPreprocessingService()
    normalized = service.normalize(sarvam("தமிழ் English हिंदी. " * 300))
    chunks = service.chunk(normalized, 900, 0)
    assert len(chunks) > 3
    assert "".join(segment.text for chunk in chunks for segment in chunk.segments) == normalized.segments[0].text
    assert {segment.segment_id for chunk in chunks for segment in chunk.segments} == {normalized.segments[0].segment_id}
    for chunk in chunks:
        assert sum(token_bound(s.model_dump_json()) + 2 for s in chunk.segments) + 2 <= 900
        assert all(s.start_time == 0 and s.end_time == 5 for s in chunk.segments)


def test_overlap_preserves_full_segments_and_no_loss():
    service = TranscriptPreprocessingService()
    normalized = service.normalize(sarvam(*[f"Turn {index}: " + "a " * 25 for index in range(12)]))
    chunks = service.chunk(normalized, 850, 290)
    ids = [s.segment_id for chunk in chunks for s in chunk.segments]
    assert set(ids) == {s.segment_id for s in normalized.segments}
    assert len(ids) > len(set(ids))


def test_evidence_validation_removes_fabricated_owners_deadlines_and_derives_times():
    segment = TranscriptPreprocessingService().normalize(sarvam("I will build the dashboard.")).segments[0]
    source = evidence(segment.model_dump())
    bundle = ExtractionBundle(action_items=[ActionItem(
        title="Build", description="Build dashboard", assigned_to="Alice", deadline="Friday",
        start_time=900, end_time=1000, evidence=[source],
    )])
    checked, failures, _ = validate_evidence(bundle, [segment])
    action = checked.action_items[0]
    assert action.assigned_to is None and action.deadline is None
    assert (action.start_time, action.end_time) == (0, 5)
    assert "action_items" in failures


@pytest.mark.parametrize("change", [
    {"segment_id": "invented"}, {"quote": "Translated evidence"},
    {"speaker": "Alice"}, {"start_time": 123}, {"end_time": 999},
])
def test_evidence_rejects_invalid_source_fields(change):
    segment = TranscriptPreprocessingService().normalize(sarvam("Original evidence.")).segments[0]
    source = evidence(segment.model_dump()).model_copy(update=change)
    checked, failures, dropped = validate_evidence(ExtractionBundle(
        action_items=[ActionItem(title="Task", description="Task", evidence=[source])],
    ), [segment])
    assert checked.action_items == [] and failures and dropped == 1


def test_semantic_audit_separates_proposals_and_rejects_unsupported_claims():
    source = Evidence(segment_id="SEG-1", quote="Maybe use Redis.")
    bundle = ExtractionBundle(
        decisions=[Decision(description="Use Redis", confirmation_status="proposed", evidence=[source])],
        commitments=[Commitment(person="Alice", commitment="Deploy tomorrow", evidence=[source])],
    )
    checked, failures, dropped = apply_review(bundle, QualityReview(findings=[
        ReviewFinding(item_ref="decisions:0", supported=True),
        ReviewFinding(item_ref="commitments:0", supported=False),
    ]))
    assert checked.decisions == [] and len(checked.decision_proposals) == 1
    assert checked.commitments == [] and failures and dropped == 1


def test_missing_review_never_accepts_claim():
    bundle = ExtractionBundle(action_items=[ActionItem(
        title="Task", description="Task", evidence=[Evidence(segment_id="x", quote="task")],
    )])
    checked, _, _ = apply_review(bundle, QualityReview())
    assert checked.action_items == []


def test_legacy_batch_lookup_and_recovery(settings):
    bot_id = str(uuid4())
    path = settings.transcript_storage_path / str(uuid4()) / f"{bot_id}.flac.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(sarvam("Existing transcript")), encoding="utf-8")
    assert TranscriptRepository(settings.transcript_storage_path).load(bot_id)["transcript"] == "Existing transcript"
    repo = MeetingIntelligenceRepository(settings.intelligence_storage_path)
    assert repo.acquire(bot_id) and not repo.acquire(bot_id)
    repo.save_job(bot_id, JobStatus.processing)
    repo.recover_interrupted_jobs()
    assert repo.job(bot_id).status == JobStatus.failed
    assert repo.acquire(bot_id)
    repo.release(bot_id)


def test_graph_short_path_selectively_retries_and_persists(settings):
    bot_id = str(uuid4())
    transcripts = TranscriptRepository(settings.transcript_storage_path)
    transcripts.save(bot_id, sarvam("We agreed to implement the dashboard."))
    llm = FakeLLM(invalid_first=True)
    repo = MeetingIntelligenceRepository(settings.intelligence_storage_path)
    report = asyncio.run(MeetingWorkflow(settings, llm, transcripts, repo).run(bot_id))
    assert len(report.requirements) == 1
    assert report.requirements[0].requirement_id.startswith("REQ-")
    assert report.metrics.quality_retries == 1 and report.metrics.chunks == 1
    assert sum(llm.extractions.values()) == 2
    assert repo.report(bot_id).model_dump() == report.model_dump()
    assert report.minutes.title is None and report.minutes.duration_seconds is None
    assert report.minutes.participants == ["Speaker 0"]
    assert report.follow_up_recommendations[0].source == "ai_generated"


def test_graph_multi_chunk_reducer_and_later_answer(settings, monkeypatch):
    # Chunk boundaries should not depend on a tokenizer cached on the test host.
    monkeypatch.setattr("app.workflows.meeting_workflow.count_tokens", token_bound)
    settings = settings.model_copy(update={"intelligence_chunk_tokens": 650, "intelligence_overlap_tokens": 0})
    bot_id = str(uuid4())
    transcripts = TranscriptRepository(settings.transcript_storage_path)
    transcripts.save(bot_id, sarvam("What is the deadline? " + "context " * 30, "The deadline is Friday. " + "context " * 30))
    llm = FakeLLM()
    repo = MeetingIntelligenceRepository(settings.intelligence_storage_path)
    report = asyncio.run(MeetingWorkflow(settings, llm, transcripts, repo).run(bot_id))
    assert report.metrics.chunks == 2
    assert len(report.requirements) == 1  # Duplicate requirements from overlapping themes merge.
    assert report.unanswered_questions == []  # Later chunk explicitly answers it.
    assert len(report.requirements[0].evidence) == 2


def test_background_submission_is_nonblocking_idempotent_and_stored_gets(settings):
    async def exercise():
        bot_id = str(uuid4())
        llm = FakeLLM(delay=0.01)
        service = MeetingIntelligenceService(settings, llm_factory=lambda config: llm)
        service.start()
        service.transcripts.save(bot_id, sarvam("Build the dashboard."))
        first, accepted = service.submit(bot_id)
        second, accepted_twice = service.submit(bot_id)
        assert accepted and not accepted_twice
        assert first.status == second.status == JobStatus.pending
        assert llm.metrics.llm_calls == 0  # HTTP submission never waits for model execution.
        await service.tasks[bot_id]
        assert service.status(bot_id).status == JobStatus.completed
        calls = llm.metrics.llm_calls
        assert service.repository.report(bot_id)
        assert service.submit(bot_id)[0].status == JobStatus.completed
        assert llm.metrics.llm_calls == calls
        await service.close()
    asyncio.run(exercise())


def test_background_failure_is_safe_and_retryable(settings):
    async def exercise():
        bot_id = str(uuid4())
        service = MeetingIntelligenceService(settings, llm_factory=lambda config: FakeLLM(failure=True))
        service.transcripts.save(bot_id, sarvam("Transcript"))
        service.submit(bot_id)
        await service.tasks[bot_id]
        assert service.status(bot_id).status == JobStatus.failed
        assert not service.repository.report(bot_id)
        assert service.submit(bot_id)[1]
        await service.close()
    asyncio.run(exercise())


def test_generation_api_validation_and_no_provider_calls(app, client):
    bot_id = str(uuid4())
    base = f"/api/v1/meeting-intelligence/{bot_id}"
    assert client.post(base + "/generate").status_code == 404
    assert client.get(base).status_code == 404
    assert client.get(base + "/status").status_code == 404
    assert client.post("/api/v1/meeting-intelligence/invalid/generate").status_code == 422
    app.state.intelligence_service.transcripts.save(bot_id, sarvam("Existing speech"))
    assert client.get(base + "/status").json()["data"]["status"] == "pending"
    assert client.post(base + "/generate").status_code == 503


def test_generation_api_202_and_cached_retrieval(app, client):
    service = MeetingIntelligenceService(app.state.settings, llm_factory=lambda config: FakeLLM())
    app.dependency_overrides[get_intelligence_service] = lambda: service
    bot_id = str(uuid4())
    service.transcripts.save(bot_id, sarvam("Build dashboard."))
    base = f"/api/v1/meeting-intelligence/{bot_id}"
    response = client.post(base + "/generate")
    assert response.status_code == 202 and response.headers["location"].endswith("/status")
    # Run in the TestClient's event loop, without timing-dependent polling.
    async def wait_for_job():
        task = service.tasks.get(bot_id)
        if task:
            await task
    client.portal.call(wait_for_job)
    assert client.get(base + "/status").json()["data"]["status"] == "completed"
    for section in ("", "/summary", "/requirements", "/action-items", "/decisions", "/risks"):
        assert client.get(base + section).status_code == 200
    assert client.post(base + "/generate").status_code == 200


def test_post_cors_preflight(client):
    response = client.options("/api/v1/meeting-intelligence/any/generate", headers={
        "Origin": "http://localhost:5000", "Access-Control-Request-Method": "POST",
    })
    assert response.status_code == 200
