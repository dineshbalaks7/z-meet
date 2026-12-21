"""App-scoped provider reuse, shared cost controls and RAG workflow entry points."""

import asyncio
from contextlib import asynccontextmanager
from time import perf_counter

from app.embeddings.gemini_embedding_service import GeminiEmbeddingService
from app.llm.groq_service import GroqService
from app.prompts.meeting_rag_prompt import RAG_ANSWER_PROMPT
from app.rag.metadata import digest, normalize_question
from app.rag.vector_store import QdrantVectorStore
from app.repositories.rag_repository import RagRepository
from app.schemas.meeting_rag import AccessScope, AnswerClaim, DraftAnswer, GeneratedAnswer, RagCitation, RagMetrics
from app.services.meeting_indexing_service import MeetingIndexingService
from app.workflows.rag_workflow import RagWorkflow


class MeetingRagService:
    def __init__(self, settings, repository=None, embeddings=None, vectors=None, llm_factory=GroqService):
        self.settings = settings
        self.repository = repository or RagRepository(settings.rag_storage_path)
        self.embeddings = embeddings or GeminiEmbeddingService(settings, self.repository)
        self.vectors = vectors or QdrantVectorStore(settings)
        self.indexing = MeetingIndexingService(settings, self.repository, self.embeddings, self.vectors)
        self.llm_factory, self._llm = llm_factory, None
        self._llm_lock = asyncio.Lock()
        self._question_slots = asyncio.Semaphore(4)
        self._request_locks = {}
        self.workflow = RagWorkflow(self)

    def local_scope(self):
        return AccessScope(organization_id=self.settings.rag_local_organization_id, project_ids=self.settings.rag_local_project_ids)

    @asynccontextmanager
    async def request_lock(self, key):
        if key not in self._request_locks:
            self._request_locks[key] = [asyncio.Lock(), 0]
        entry = self._request_locks[key]
        entry[1] += 1
        try:
            async with entry[0]:
                yield
        finally:
            entry[1] -= 1
            if entry[1] == 0:
                self._request_locks.pop(key, None)

    async def run(self, request, scope, mode="ask"):
        key = digest([mode, normalize_question(request.question), scope.model_dump(), request.filters.model_dump(mode="json"), getattr(request, "answer_language", None)])
        async with self.request_lock(key):
            async with self._question_slots:
                return await self.workflow.run(request, scope, mode)

    async def generate(self, question, language, context):
        async with self._llm_lock:
            if self._llm is None:
                # RAG uses ONE generation attempt; no automatic repair/retry calls.
                config = self.settings.model_copy(update={
                    "llm_max_retries": 0,
                    "llm_max_output_tokens": self.settings.rag_answer_max_output_tokens,
                    "llm_reasoning_effort": "low" if self.settings.groq_model in ("openai/gpt-oss-20b", "openai/gpt-oss-120b") else None,
                })
                self._llm = self.llm_factory(config)
                # Keep native strict schema enforcement on supported models. Never
                # spend another request negotiating a fallback answer format.
                if isinstance(self._llm, GroqService):
                    self._llm.allow_format_fallback = False
                    # This client is shared across separate user questions, so a
                    # failed question must not poison later explicit requests.
                    self._llm.stop_queued_on_rejection = False
            before = self._llm.metrics.model_copy(deep=True)
            started = perf_counter()
            compact = isinstance(self._llm, GroqService)
            answer = await self._llm.generate(DraftAnswer if compact else GeneratedAnswer, RAG_ANSWER_PROMPT, {
                "question": question, "answer_language": language, "records": context,
            })
            if compact:
                answer = expand_draft(answer, context)
            after = self._llm.metrics
            return answer, RagMetrics(
                llm_latency_seconds=perf_counter() - started,
                llm_api_calls=after.llm_calls - before.llm_calls,
                input_tokens=after.input_tokens - before.input_tokens,
                output_tokens=after.output_tokens - before.output_tokens,
                usage_complete=after.usage_complete,
            )

    def health(self):
        return {
            "mode": "single_user_local_development" if self.settings.app_env != "production" else "requires_trusted_authentication",
            "gemini_configured": bool(self.settings.gemini_api_key and self.settings.gemini_api_key.get_secret_value().strip()),
            "embedding_model": self.settings.gemini_embedding_model,
            "embedding_dimension": self.settings.embedding_dimension,
            "qdrant_configured": self.vectors.configured,
            "collection": self.settings.qdrant_collection,
            "collection_validated_this_process": getattr(self.vectors, "_ready", False),
            "keyword_backend": "sqlite_fts5_bm25",
            "live_provider_health_checked": False,
            "auto_index_enabled": self.settings.rag_auto_index_enabled,
            "neural_reranking": False,
        }

    async def close(self):
        await self.indexing.close()
        await self.embeddings.close()
        await self.vectors.close()
        if self._llm:
            client = getattr(getattr(self._llm, "client", None), "root_async_client", None)
            if client:
                await client.close()


def expand_draft(draft: DraftAnswer, context: list[dict]) -> GeneratedAnswer:
    """Resolve minimal citations only against evidence actually shown to the model."""
    chunks = {record["chunk_id"]: record for record in context}
    claims = []
    for claim in draft.claims:
        citations = []
        for reference in claim.citations:
            chunk = chunks.get(reference.chunk_id)
            source = next((entry for entry in chunk["evidence"]
                if entry["segment_id"] == reference.segment_id
                and reference.evidence.strip() and reference.evidence in entry["quote"]), None) if chunk else None
            if source is None:
                citations = []
                break
            citations.append(RagCitation(
                **{key: chunk.get(key) for key in ("chunk_id", "meeting_id", "bot_id", "meeting_title", "meeting_date", "source_type")},
                **{key: source.get(key) for key in ("speaker", "start_time", "end_time")},
                segment_ids=[reference.segment_id], evidence=reference.evidence,
            ))
        claims.append(AnswerClaim(text=claim.text, citations=citations))
    return GeneratedAnswer(sufficient=draft.sufficient, claims=claims)
