"""App-scoped, lightweight background jobs for the local single-worker backend."""

import asyncio
import logging

from app.core.config import Settings
from app.llm.groq_service import GroqService, LLMServiceError
from app.repositories.meeting_intelligence_repository import (
    MeetingIntelligenceRepository, TranscriptRepository, canonical_bot_id,
)
from app.schemas.meeting_intelligence import IntelligenceJob, JobStatus
from app.services.transcript_preprocessing_service import TranscriptPreprocessingService
from app.workflows.meeting_workflow import MeetingWorkflow
from app.services.local_job_queue import LocalJobQueue

logger = logging.getLogger(__name__)


class MeetingIntelligenceService:
    def __init__(self, settings: Settings, llm_factory=GroqService):
        self.settings, self.llm_factory = settings, llm_factory
        self.repository = MeetingIntelligenceRepository(settings.intelligence_storage_path)
        self.transcripts = TranscriptRepository(settings.transcript_storage_path)
        self.queue = LocalJobQueue()
        self.tasks = self.queue.tasks
        self.on_completed = None
        # Bound total hosted work as well as per-report chunk concurrency.
        self._jobs = self.queue.semaphore

    def start(self):
        self.repository.recover_interrupted_jobs()

    def submit(self, bot_id: str) -> tuple[IntelligenceJob, bool]:
        bot_id = canonical_bot_id(bot_id)
        current = self.repository.job(bot_id)
        if current and current.status in (JobStatus.pending, JobStatus.processing):
            return current, False
        if self.repository.report(bot_id):
            return self.repository.save_job(bot_id, JobStatus.completed), False
        raw = self.transcripts.load(bot_id)
        # Fast local validation before accepting the job. Never calls STT/Meeting BaaS.
        TranscriptPreprocessingService().normalize(raw)
        # Missing credentials are a configuration error, not a background failure.
        if self.llm_factory is GroqService:
            if not self.settings.groq_api_key or not self.settings.groq_api_key.get_secret_value().strip():
                raise LLMServiceError("GROQ_API_KEY is not configured")
        if len(self.tasks) >= 16:
            raise OverflowError("Local intelligence queue is full")
        if not self.repository.acquire(bot_id):
            return self.repository.job(bot_id) or IntelligenceJob(bot_id=bot_id), False
        try:
            job = self.repository.save_job(bot_id, JobStatus.pending)
            self.queue.schedule(bot_id, self._process(bot_id))
            return job, True
        except BaseException:
            self.repository.release(bot_id)
            raise

    async def _process(self, bot_id: str):
        try:
            async with self._jobs:
                self.repository.save_job(bot_id, JobStatus.processing)
                llm = self.llm_factory(self.settings)
                workflow = MeetingWorkflow(self.settings, llm, self.transcripts, self.repository)
                await asyncio.wait_for(workflow.run(bot_id), self.settings.intelligence_job_timeout)
                self.repository.save_job(bot_id, JobStatus.completed)
                if self.on_completed is not None:
                    try:
                        self.on_completed(bot_id)
                    except Exception:
                        # Optional indexing must never turn a completed report into a failure.
                        logger.warning("Automatic RAG indexing was not queued bot_id=%s", bot_id)
        except asyncio.CancelledError:
            self.repository.save_job(bot_id, JobStatus.failed, "Processing interrupted by server shutdown; submit again.")
            raise
        except LLMServiceError as exc:
            # Only our adapter's fixed, sanitized messages may be exposed.
            self.repository.save_job(bot_id, JobStatus.failed, str(exc))
            logger.warning("Intelligence job failed bot_id=%s category=llm reason=%s", bot_id, str(exc))
        except asyncio.TimeoutError:
            self.repository.save_job(bot_id, JobStatus.failed, "Processing time limit exceeded; submit again.")
            logger.warning("Intelligence job timed out bot_id=%s", bot_id)
        except Exception as exc:
            # Never log raw exception bodies: provider errors may contain transcript text.
            logger.error("Intelligence job failed bot_id=%s category=%s", bot_id, type(exc).__name__)
            self.repository.save_job(bot_id, JobStatus.failed, "Intelligence generation failed; check configuration and transcript format.")
        finally:
            self.repository.release(bot_id)

    def status(self, bot_id: str) -> IntelligenceJob:
        current = self.repository.job(bot_id)
        if current:
            return current
        if self.repository.report(bot_id):
            return IntelligenceJob(bot_id=canonical_bot_id(bot_id), status=JobStatus.completed)
        self.transcripts.load(bot_id)
        return IntelligenceJob(bot_id=canonical_bot_id(bot_id))

    async def close(self):
        await self.queue.close()
