"""Durable, server-owned orchestration for meetings explicitly enrolled by the user."""

import asyncio
import logging
from datetime import datetime, timezone
from time import monotonic
from typing import Literal

from pydantic import BaseModel, Field

from app.repositories.meeting_intelligence_repository import atomic_json, canonical_bot_id
from app.schemas.meeting_rag import AccessScope
from app.services.local_job_queue import LocalJobQueue
from app.services.meeting_transcription_service import MeetingTranscriptionService

logger = logging.getLogger(__name__)


class ProcessingError(RuntimeError):
    """Sanitized orchestration failure; never contains a provider response."""


class ProcessingJob(BaseModel):
    bot_id: str
    status: Literal["running", "completed", "failed", "needs_attention"] = "running"
    stage: Literal["waiting_recording", "waiting_audio", "transcribing", "intelligence", "indexing", "completed"] = "waiting_recording"
    bot_status: str | None = None
    error: str | None = None
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    scope: AccessScope

    def public(self):
        return self.model_dump(mode="json", exclude={"scope"})


def unwrap(value):
    while isinstance(value, dict) and isinstance(value.get("data"), dict):
        value = value["data"]
    return value if isinstance(value, dict) else {}


def status_code(value):
    value = unwrap(value)
    status = value.get("status", value.get("state"))
    return status.get("code", status.get("status")) if isinstance(status, dict) else status


class MeetingProcessingService:
    def __init__(self, settings, intelligence, rag):
        self.settings, self.intelligence, self.rag = settings, intelligence, rag
        self.queue = LocalJobQueue(capacity=32)
        self.transcripts = intelligence.transcripts
        self._transcriptions = {}
        self._transcription_slots = asyncio.Semaphore(1)

    def _path(self, bot_id):
        return self.settings.intelligence_storage_path / canonical_bot_id(bot_id) / "processing.json"

    def _save(self, job):
        job.updated_at = datetime.now(timezone.utc)
        atomic_json(self._path(job.bot_id), job.model_dump(mode="json"))

    def status(self, bot_id, scope):
        path = self._path(bot_id)
        if not path.is_file():
            raise FileNotFoundError("Automatic processing has not been enabled for this meeting")
        job = ProcessingJob.model_validate_json(path.read_text(encoding="utf-8"))
        if job.scope != scope:
            raise PermissionError("Meeting processing is outside the authorized scope")
        return job

    def _has_transcript(self, bot_id):
        try:
            self.transcripts.load(bot_id)
            return True
        except FileNotFoundError:
            return False

    def submit(self, bot_id, scope):
        bot_id = canonical_bot_id(bot_id)
        if bot_id in self.queue.tasks:
            return self.status(bot_id, scope)
        path = self._path(bot_id)
        if path.is_file():
            job = self.status(bot_id, scope)
            if job.status == "completed":
                return job
            if job.stage == "transcribing" and not self._has_transcript(bot_id):
                raise ValueError("An earlier transcription may still be running. Check its provider status before starting another transcription.")
        else:
            job = ProcessingJob(bot_id=bot_id, scope=scope)
        if len(self.queue.tasks) >= self.queue.capacity:
            raise OverflowError("Automatic meeting processing queue is full")
        job.status, job.error = "running", None
        self._save(job)
        self.queue.schedule(bot_id, self._run(job))
        return job

    def start(self):
        # Only explicitly enrolled meetings are resumed; opening the app never
        # sweeps old transcripts into billable work.
        for path in self.settings.intelligence_storage_path.glob("*/processing.json"):
            try:
                job = ProcessingJob.model_validate_json(path.read_text(encoding="utf-8"))
                if job.status not in ("running", "needs_attention"):
                    continue
                if job.stage in ("waiting_recording", "waiting_audio") or (job.stage == "transcribing" and self._has_transcript(job.bot_id)):
                    self.submit(job.bot_id, job.scope)
                elif job.stage == "intelligence" and self.intelligence.repository.report(job.bot_id):
                    self.submit(job.bot_id, job.scope)
                elif job.stage == "indexing" and self.rag.repository.job(job.bot_id) and self.rag.repository.job(job.bot_id).status == "completed":
                    job.stage, job.status, job.error = "completed", "completed", None
                    self._save(job)
                else:
                    job.status = "needs_attention"
                    job.error = "Processing was interrupted. Existing work was preserved; paid stages were not automatically repeated."
                    self._save(job)
            except Exception:
                logger.warning("Unable to recover meeting processing checkpoint bot_id=%s", path.parent.name)

    async def transcribe(self, bot_id):
        bot_id = canonical_bot_id(bot_id)
        if self._has_transcript(bot_id):
            return self.transcripts.load(bot_id)
        existing = self._transcriptions.get(bot_id)
        if existing:
            return await asyncio.shield(existing)

        async def perform():
            async with self._transcription_slots:
                if self._has_transcript(bot_id):
                    return self.transcripts.load(bot_id)
                return await MeetingTranscriptionService().transcribe_meeting(bot_id)

        task = asyncio.create_task(perform(), name=f"transcription:{bot_id}")
        self._transcriptions[bot_id] = task
        task.add_done_callback(lambda done: self._transcriptions.pop(bot_id, None))
        return await asyncio.shield(task)

    async def _wait_recording(self, job):
        from app.integrations.meeting_baas_service import MeetingBaasService
        service = MeetingBaasService()
        started = monotonic()
        completed_at = None
        read_failures = 0
        while monotonic() - started < self.settings.meeting_processing_wait_timeout:
            try:
                state = status_code(await service.get_bot_status(job.bot_id))
                job.bot_status = state if isinstance(state, str) else None
                if state == "failed":
                    raise ProcessingError("The recording bot failed; no new transcription was started")
                if state == "completed":
                    job.stage = "waiting_audio"
                    completed_at = completed_at or monotonic()
                    details = unwrap(await service.get_bot_details(job.bot_id))
                    if isinstance(details.get("audio"), str) and details["audio"]:
                        self._save(job)
                        return
                    if monotonic() - completed_at > 900:
                        raise ProcessingError("The meeting ended but no recording became available")
                self._save(job)
                read_failures = 0
            except ProcessingError:
                raise
            except Exception:
                # Retry read-only status checks, never failed transcription calls.
                read_failures += 1
                if read_failures >= 6:
                    raise ProcessingError("Unable to read recording status; check the meeting service connection") from None
            await asyncio.sleep(self.settings.meeting_processing_poll_interval)
        raise ProcessingError("Timed out waiting for the meeting recording")

    async def _run(self, job):
        try:
            if not self._has_transcript(job.bot_id):
                await self._wait_recording(job)
                job.stage = "transcribing"
                self._save(job)  # Checkpoint BEFORE the billable call.
                await self.transcribe(job.bot_id)

            job.stage = "intelligence"
            self._save(job)
            intelligence, _ = self.intelligence.submit(job.bot_id)
            task = self.intelligence.tasks.get(job.bot_id)
            if task:
                await asyncio.shield(task)
            intelligence = self.intelligence.status(job.bot_id)
            if intelligence.status != "completed":
                raise ProcessingError(intelligence.error or "Intelligence generation did not complete")

            job.stage = "indexing"
            self._save(job)
            indexed, _ = self.rag.indexing.submit(job.bot_id, job.scope)
            task = self.rag.indexing.tasks.get(job.bot_id)
            if task:
                await asyncio.shield(task)
            indexed = self.rag.indexing.status(job.bot_id, job.scope)
            if indexed.status != "completed":
                raise ProcessingError(indexed.error or "Knowledge indexing did not complete")
            job.stage, job.status, job.error = "completed", "completed", None
        except asyncio.CancelledError:
            # Waiting can safely resume. In-flight paid stages require inspecting
            # their saved results rather than submitting again after a restart.
            if job.stage not in ("waiting_recording", "waiting_audio"):
                job.status = "needs_attention"
                job.error = "Processing was interrupted. Check existing results before retrying this stage."
            raise
        except Exception as exc:
            job.status = "needs_attention" if job.stage == "transcribing" else "failed"
            job.error = str(exc) if isinstance(exc, ProcessingError) else "Automatic processing failed; check provider configuration and quota. No automatic paid retry was made."
            logger.warning("Automatic processing stopped bot_id=%s stage=%s category=%s", job.bot_id, job.stage, type(exc).__name__)
        finally:
            self._save(job)

    async def close(self):
        await self.queue.close()
        tasks = list(self._transcriptions.values())
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
