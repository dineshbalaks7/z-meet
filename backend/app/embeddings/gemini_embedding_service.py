"""Reusable official Google Gen AI client with content-addressed embedding caches."""

import asyncio
import math
import re
from time import perf_counter

import httpx
from google import genai
from google.genai import errors, types

from app.rag.metadata import digest
from app.schemas.meeting_rag import RagMetrics
from app.services.transcript_preprocessing_service import token_bound


class EmbeddingError(RuntimeError):
    """Sanitized embedding configuration/provider error."""


class GeminiEmbeddingService:
    def __init__(self, settings, repository, client=None):
        self.settings, self.repository = settings, repository
        self._client = client
        self._lock = asyncio.Lock()

    @property
    def client(self):
        if self._client is None:
            key = self.settings.gemini_api_key
            if not key or not key.get_secret_value().strip():
                raise EmbeddingError("GEMINI_API_KEY is not configured")
            self._client = genai.Client(
                api_key=key.get_secret_value(),
                http_options=types.HttpOptions(
                    timeout=int(self.settings.embedding_timeout * 1000),
                    retry_options=types.HttpRetryOptions(attempts=1),
                ),
            )
        return self._client

    def validate_vector(self, values):
        if values is None or len(values) != self.settings.embedding_dimension:
            raise EmbeddingError("Gemini returned a vector with an unexpected dimension")
        if not all(isinstance(value, (int, float)) and math.isfinite(value) for value in values):
            raise EmbeddingError("Gemini returned a non-finite embedding")
        norm = math.sqrt(math.fsum(value * value for value in values))
        if norm == 0:
            raise EmbeddingError("Gemini returned a zero embedding")
        return [value / norm for value in values]

    async def embed(self, texts, task, metrics: RagMetrics, owner=None, partition="local-user"):
        if task not in ("RETRIEVAL_DOCUMENT", "RETRIEVAL_QUERY"):
            raise ValueError("Unsupported embedding retrieval task")
        if any(not text.strip() or token_bound(text) > 2048 for text in texts):
            raise EmbeddingError("Embedding text exceeds the safe 2048-token input budget")
        config = self.settings
        keys = [digest([partition, config.gemini_embedding_model, config.embedding_dimension, task, text]) for text in texts]
        result = {}
        async with self._lock:
            for key, text in zip(keys, texts):
                if key in result:
                    continue
                if task == "RETRIEVAL_DOCUMENT":
                    cached = self.repository.embedding(key, owner, config.rag_embedding_cache_ttl_seconds)
                else:
                    cached = self.repository.cache_get("query_embedding", key) if config.rag_cache_enabled else None
                if cached is not None:
                    result[key] = self.validate_vector(cached)
                    metrics.embedding_cache_hits += 1
                else:
                    metrics.embedding_cache_misses += 1
            missing = list(dict.fromkeys(key for key in keys if key not in result))
            by_key = dict(zip(keys, texts))
            for offset in range(0, len(missing), config.embedding_batch_size):
                batch = missing[offset:offset + config.embedding_batch_size]
                response = await self._request([by_key[key] for key in batch], task, metrics)
                embeddings = response.embeddings or []
                if len(embeddings) != len(batch):
                    raise EmbeddingError("Gemini returned an incomplete embedding batch")
                usage = getattr(response, "usage_metadata", None)
                if usage is not None:
                    count = getattr(usage, "prompt_token_count", None)
                    if count is not None:
                        metrics.embedding_input_tokens += count
                        metrics.embedding_usage_available = True
                for key, embedding in zip(batch, embeddings):
                    statistics = getattr(embedding, "statistics", None)
                    if statistics and statistics.truncated:
                        raise EmbeddingError("Gemini truncated embedding input; reduce chunk size")
                    if statistics and statistics.token_count is not None:
                        metrics.embedding_input_tokens += int(statistics.token_count)
                        metrics.embedding_usage_available = True
                    vector = self.validate_vector(embedding.values)
                    result[key] = vector
                    if task == "RETRIEVAL_DOCUMENT":
                        self.repository.save_embedding(key, vector, owner, config.rag_embedding_cache_ttl_seconds)
                    elif config.rag_cache_enabled:
                        self.repository.cache_put("query_embedding", key, vector, config.rag_embedding_cache_ttl_seconds)
        return [result[key] for key in keys]

    async def _request(self, texts, task, metrics):
        started = perf_counter()
        try:
            return await self._perform_request(texts, task, metrics)
        finally:
            metrics.embedding_duration_seconds += perf_counter() - started

    async def _perform_request(self, texts, task, metrics):
        for attempt in range(self.settings.embedding_max_retries + 1):
            try:
                client = self.client  # Missing configuration is not a billable attempt.
                metrics.embedding_api_calls += 1
                return await asyncio.wait_for(client.aio.models.embed_content(
                    model=self.settings.gemini_embedding_model, contents=texts,
                    config=types.EmbedContentConfig(task_type=task, output_dimensionality=self.settings.embedding_dimension),
                ), timeout=self.settings.embedding_timeout)
            except errors.APIError as error:
                code = int(error.code or 0)
                if code == 404:
                    raise EmbeddingError("Configured Gemini embedding model is unavailable; no alternate model was selected") from None
                if code not in (408, 429, 500, 502, 503, 504) or attempt >= self.settings.embedding_max_retries:
                    raise EmbeddingError("Gemini embedding request failed; check model, key, quota and dimensions") from None
                delay = min(2 ** attempt, 30)
                if code == 429:
                    # google.rpc.RetryInfo often supplies retryDelay inside error details.
                    match = re.search(r"retryDelay['\"]?\s*:\s*['\"]([0-9.]+)s", str(getattr(error, "details", "")))
                    delay = max(delay, float(match.group(1))) if match else max(delay, 10)
                if delay > 60:
                    raise EmbeddingError("Gemini quota requires a later retry") from None
                await asyncio.sleep(delay)
            except (httpx.TransportError, asyncio.TimeoutError):
                if attempt >= self.settings.embedding_max_retries:
                    raise EmbeddingError("Gemini embedding request timed out or could not connect") from None
                await asyncio.sleep(min(2 ** attempt, 30))
        raise EmbeddingError("Gemini embedding retry budget exhausted")

    async def close(self):
        if self._client is not None:
            await self._client.aio.aclose()
