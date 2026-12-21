"""Independent semantic and keyword channels; vector payloads are not authoritative."""

import asyncio
from time import perf_counter

from app.embeddings.gemini_embedding_service import EmbeddingError
from app.rag.metadata import digest
from app.rag.vector_store import VectorStoreError
from app.schemas.meeting_rag import RagMetrics, SearchHit


class HybridRetriever:
    def __init__(self, settings, repository, embeddings, vectors):
        self.settings, self.repository = settings, repository
        self.embeddings, self.vectors = embeddings, vectors

    async def embed_query(self, state):
        metrics = RagMetrics()
        try:
            vector = (await self.embeddings.embed([state["question"]], "RETRIEVAL_QUERY", metrics,
                partition=digest(state["scope"].model_dump())))[0]
            return {"vector": vector, "metric_parts": [metrics]}
        except EmbeddingError as error:
            return {"vector": None, "metric_parts": [metrics], "warnings": [str(error) + "; semantic retrieval unavailable."]}

    async def semantic(self, state):
        metrics = RagMetrics()
        if state.get("vector") is None:
            return {"semantic": [], "metric_parts": [metrics]}
        started = perf_counter()
        try:
            candidates = await self.vectors.search(state["vector"], state["manifests"], state["filters"], self.settings.rag_vector_top_k)
            # A remote vector result can only select a locally active authorized chunk.
            chunks = self.repository.get_chunks([key for key, score in candidates], state["scope"], state["filters"])
            hits = [SearchHit(chunk=chunks[key], semantic_score=score) for key, score in candidates if key in chunks]
            return {"semantic": hits, "metric_parts": [metrics]}
        except VectorStoreError as error:
            return {"semantic": [], "metric_parts": [metrics], "warnings": [str(error) + "; using keyword retrieval if available."]}
        finally:
            metrics.semantic_latency_seconds = perf_counter() - started

    async def keyword(self, state):
        started = perf_counter()
        hits = await asyncio.to_thread(self.repository.keyword_search, state["question"], state["scope"], state["filters"], self.settings.rag_keyword_top_k)
        return {"keyword": hits, "metric_parts": [RagMetrics(keyword_latency_seconds=perf_counter() - started)]}
