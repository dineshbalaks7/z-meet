"""Deterministic provider doubles; these never connect to any service."""

import hashlib
from types import SimpleNamespace

from google.genai import types

from app.rag.vector_store import VectorStoreError
from app.schemas.meeting_intelligence import ProcessingMetrics
from app.schemas.meeting_rag import AnswerClaim, GeneratedAnswer, RagCitation


class FakeGeminiClient:
    def __init__(self, dimension=768):
        self.dimension = dimension
        self.calls = []
        self.error = None
        self.aio = SimpleNamespace(models=SimpleNamespace(embed_content=self.embed), aclose=self.close)

    async def embed(self, **kwargs):
        self.calls.append(kwargs)
        if self.error:
            raise self.error
        vectors = []
        for text in kwargs["contents"]:
            digest = hashlib.sha256(text.encode()).digest()
            vector = [float(digest[index % len(digest)] + 1) for index in range(self.dimension)]
            vectors.append(types.ContentEmbedding(values=vector))
        return types.EmbedContentResponse(embeddings=vectors)

    async def close(self):
        pass


class FakeVectors:
    def __init__(self):
        self.points = {}
        self.calls = []
        self.fail_upsert = False
        self.fail_search = False
        self.fail_delete = False
        self.return_empty = False

    async def ensure_collection(self, create=False):
        self.calls.append(("ensure", create))

    async def upsert(self, chunks, vectors):
        self.calls.append(("upsert", len(chunks)))
        if self.fail_upsert:
            raise VectorStoreError("Mocked upsert failed")
        for chunk in chunks:
            self.points[(chunk.bot_id, chunk.revision, chunk.chunk_id)] = chunk.model_copy(deep=True)

    async def search(self, vector, manifests, filters, limit):
        self.calls.append(("search", tuple(manifests)))
        if self.fail_search:
            raise VectorStoreError("Mocked vector retrieval unavailable")
        if self.return_empty:
            return []
        from app.repositories.rag_repository import RagRepository
        result = []
        for chunk in self.points.values():
            if chunk.bot_id + ":" + chunk.revision in manifests and RagRepository.chunk_matches(chunk, filters):
                result.append((chunk.chunk_id, 0.85))
        return result[:limit]

    async def delete_meeting(self, bot_id, keep_revision=None):
        self.calls.append(("delete", bot_id, keep_revision))
        if self.fail_delete:
            raise VectorStoreError("Mocked deletion failed")
        self.points = {key: value for key, value in self.points.items() if key[0] != bot_id or (keep_revision is not None and key[1] == keep_revision)}

    async def close(self):
        pass


class FakeGroq:
    def __init__(self, invalid=False, insufficient=False):
        self.metrics = ProcessingMetrics(model="mock-groq")
        self.calls = []
        self.invalid, self.insufficient = invalid, insufficient

    async def generate(self, schema, prompt, payload):
        self.calls.append(payload)
        self.metrics.llm_calls += 1
        self.metrics.input_tokens += 20
        self.metrics.output_tokens += 10
        if self.insufficient:
            return GeneratedAnswer()
        record = payload["records"][0]
        source = record["evidence"][0]
        citation = RagCitation(
            chunk_id="invented-chunk" if self.invalid else record["chunk_id"],
            bot_id=record["bot_id"], meeting_id=record["meeting_id"],
            meeting_title=record["meeting_title"], meeting_date=record["meeting_date"],
            speaker=source["speaker"], start_time=source["start_time"], end_time=source["end_time"],
            segment_ids=[source["segment_id"]], evidence=source["quote"], source_type=record["source_type"],
        )
        return GeneratedAnswer(sufficient=True, claims=[AnswerClaim(text="Supported meeting statement.", citations=[citation])])
