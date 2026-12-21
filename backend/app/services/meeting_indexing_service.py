"""Incremental background indexing; Qdrant writes are staged by revision."""

import asyncio
import json
import logging
from contextlib import nullcontext
from datetime import datetime, timezone
from time import perf_counter

from app.rag.chunking import CHUNK_VERSION, RagChunker
from app.rag.metadata import check_scope, digest, metadata_from_source
from app.repositories.meeting_intelligence_repository import MeetingIntelligenceRepository, TranscriptRepository, canonical_bot_id
from app.schemas.meeting_intelligence import JobStatus
from app.schemas.meeting_rag import AccessScope, IndexJob, RagMetrics
from app.services.local_job_queue import LocalJobQueue
from app.services.transcript_preprocessing_service import TranscriptPreprocessingService

logger = logging.getLogger(__name__)


class MeetingIndexingService:
    def __init__(self, settings, repository, embeddings, vectors):
        self.settings, self.repository = settings, repository
        self.embeddings, self.vectors = embeddings, vectors
        self.transcripts = TranscriptRepository(settings.transcript_storage_path)
        self.reports = MeetingIntelligenceRepository(settings.intelligence_storage_path)
        self.queue = LocalJobQueue(capacity=4)
        self.tasks = self.queue.tasks
        self._deleting = set()

    def start(self):
        self.repository.recover()

    def snapshot(self, bot_id, scope):
        raw = self.transcripts.load(bot_id)
        normalized = TranscriptPreprocessingService().normalize(raw)
        metadata = metadata_from_source(bot_id, normalized)
        check_scope(metadata, scope)
        self.repository.manifest(bot_id, scope, active_only=False)
        report = self.reports.report(bot_id)
        report_data = report.model_dump(mode="json", exclude={"metrics", "generated_at", "warnings", "transcript"}) if report else None
        source_hash = digest([raw, report_data, CHUNK_VERSION,
            self.settings.gemini_embedding_model, self.settings.embedding_dimension,
            self.settings.rag_chunk_size_tokens, self.settings.rag_chunk_overlap_tokens,
            self.settings.qdrant_url, self.settings.qdrant_collection])
        return normalized, metadata, report, source_hash

    def submit(self, bot_id, scope: AccessScope, force=False):
        bot_id = canonical_bot_id(bot_id)
        if bot_id in self._deleting:
            raise OverflowError("Meeting knowledge deletion is in progress")
        current = self.repository.job(bot_id)
        if current and current.metadata:
            check_scope(current.metadata, scope)
        if bot_id in self.tasks:
            return current, False
        snapshot = self.snapshot(bot_id, scope)
        normalized, metadata, report, source_hash = snapshot
        manifest = self.repository.manifest(bot_id, scope)
        if not force and manifest and manifest["source_hash"] == source_hash:
            job = IndexJob(bot_id=bot_id, status=JobStatus.completed, indexed_chunks=manifest["chunk_count"], metadata=metadata)
            self.repository.save_job(job)
            return job, False
        if len(self.tasks) >= self.queue.capacity:
            raise OverflowError("Local indexing queue is full")
        job = IndexJob(bot_id=bot_id, metadata=metadata)
        self.repository.save_job(job)
        self.queue.schedule(bot_id, self._run(job, snapshot, scope))
        return job, True

    async def _run(self, job, snapshot, scope):
        started = perf_counter()
        try:
            async with self.queue.semaphore:
                job.status = JobStatus.processing
                job.updated_at = datetime.now(timezone.utc)
                self.repository.save_job(job)
                with self.vectors.measure(job.metrics) if hasattr(self.vectors, "measure") else nullcontext():
                    await asyncio.wait_for(self._index(job, snapshot, scope), self.settings.rag_job_timeout)
                job.status = JobStatus.completed
        except asyncio.CancelledError:
            job.status, job.error = JobStatus.failed, "Indexing interrupted; cached embeddings can be reused on resubmission."
            raise
        except Exception as error:
            job.status = JobStatus.failed
            job.error = "Indexing failed; check Gemini/Qdrant configuration, source data and quotas."
            from app.embeddings.gemini_embedding_service import EmbeddingError
            from app.rag.vector_store import VectorStoreError
            if isinstance(error, (EmbeddingError, VectorStoreError)):
                job.error = str(error)
            logger.warning("RAG indexing failed bot_id=%s category=%s", job.bot_id, type(error).__name__)
        finally:
            job.metrics.total_seconds = round(perf_counter() - started, 4)
            job.updated_at = datetime.now(timezone.utc)
            self.repository.save_job(job)

    async def _index(self, job, snapshot, scope):
        normalized, metadata, report, source_hash = snapshot
        chunks, revision = await asyncio.to_thread(RagChunker(self.settings).build, normalized, report, metadata)
        if not chunks:
            raise ValueError("No valid meeting knowledge to index")
        await self.vectors.ensure_collection(create=True)  # Validate storage before any paid embeddings.
        size = self.settings.embedding_batch_size
        for offset in range(0, len(chunks), size):
            batch = chunks[offset:offset + size]
            vectors = await self.embeddings.embed([chunk.content for chunk in batch], "RETRIEVAL_DOCUMENT", job.metrics, owner=job.bot_id, partition=digest(scope.model_dump()))
            await self.vectors.upsert(batch, vectors)
        # Atomic local visibility is the commit point; old active knowledge remains
        # available if any embedding/upsert above fails.
        await asyncio.to_thread(self.repository.activate, metadata, revision, chunks, normalized.segments, source_hash)
        job.indexed_chunks = len(chunks)
        if report is None:
            job.warnings.append("Transcript-only indexing; no existing intelligence report was regenerated.")
        try:
            await self.vectors.delete_meeting(job.bot_id, keep_revision=revision)
        except Exception:
            job.warnings.append("New revision is active; stale Qdrant revision cleanup must be retried with force indexing.")

    def status(self, bot_id, scope):
        job = self.repository.job(bot_id)
        if job:
            if job.metadata:
                check_scope(job.metadata, scope)
            return job
        normalized, metadata, report, source_hash = self.snapshot(bot_id, scope)
        return IndexJob(bot_id=bot_id, metadata=metadata)

    async def refresh_metadata(self, bot_id, scope):
        """Update filtering and citation metadata without creating new embeddings."""
        bot_id = canonical_bot_id(bot_id)
        if bot_id in self.tasks or bot_id in self._deleting:
            raise OverflowError("Meeting indexing is busy; synchronize metadata after it finishes")
        self._deleting.add(bot_id)
        try:
            await self._refresh_metadata(bot_id, scope)
        finally:
            self._deleting.discard(bot_id)

    async def _refresh_metadata(self, bot_id, scope):
        manifest = self.repository.manifest(bot_id, scope)
        if not manifest:
            return
        _, metadata, _, source_hash = self.snapshot(bot_id, scope)
        if json.loads(manifest["metadata"]) == metadata.model_dump(mode="json"):
            return
        revision = digest([manifest["revision"], metadata.model_dump(mode="json")])
        # Publish remote payloads before switching local visibility. Old cached
        # answers become inaccessible through the new knowledge revision.
        await self.vectors.update_meeting_metadata(bot_id, manifest["revision"], revision, metadata)
        self.repository.revise_metadata(bot_id, manifest["revision"], revision, metadata, source_hash)
        job = self.repository.job(bot_id)
        if job:
            job.metadata = metadata
            self.repository.save_job(job)

    async def delete(self, bot_id, scope):
        bot_id = canonical_bot_id(bot_id)
        if bot_id in self._deleting:
            raise OverflowError("Meeting knowledge update is in progress")
        manifest = self.repository.manifest(bot_id, scope, active_only=False)
        job = self.repository.job(bot_id)
        if job and job.metadata:
            check_scope(job.metadata, scope)
        if not manifest and not job:
            raise FileNotFoundError("No indexed knowledge for this meeting")
        self._deleting.add(bot_id)
        try:
            task = self.tasks.get(bot_id)
            if task:
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)
            self.repository.hide(bot_id, scope)
            # Local tombstone keeps failed cloud deletions invisible and retryable.
            try:
                await self.vectors.delete_meeting(bot_id)
            except Exception:
                failure = job or IndexJob(bot_id=bot_id)
                failure.status, failure.error = JobStatus.failed, "Qdrant deletion failed; knowledge is hidden locally. Retry deletion."
                self.repository.save_job(failure)
                raise
            self.repository.delete(bot_id)
        finally:
            self._deleting.discard(bot_id)

    async def close(self):
        await self.queue.close()
