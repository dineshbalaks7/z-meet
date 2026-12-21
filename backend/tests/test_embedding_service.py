import asyncio
import math

import pytest
from google.genai import errors

from app.core.config import Settings
from app.embeddings.gemini_embedding_service import EmbeddingError, GeminiEmbeddingService
from app.repositories.rag_repository import RagRepository
from app.schemas.meeting_rag import RagMetrics
from tests.rag_fakes import FakeGeminiClient


@pytest.fixture
def embedding_setup(tmp_path):
    settings = Settings(_env_file=None, rag_storage_dir=tmp_path, embedding_dimension=768, embedding_batch_size=2)
    repository = RagRepository(tmp_path)
    client = FakeGeminiClient()
    return settings, repository, client, GeminiEmbeddingService(settings, repository, client)


def test_document_query_tasks_batching_normalization_and_cache(embedding_setup):
    settings, repository, client, service = embedding_setup
    async def exercise():
        metrics = RagMetrics()
        vectors = await service.embed(["தமிழ் API", "Hindi हिंदी", "English", "தமிழ் API"], "RETRIEVAL_DOCUMENT", metrics, owner="meeting-A")
        assert len(client.calls) == 2
        assert client.calls[0]["config"].task_type == "RETRIEVAL_DOCUMENT"
        assert client.calls[0]["config"].output_dimensionality == 768
        assert len(vectors[0]) == 768 and math.isclose(sum(v * v for v in vectors[0]), 1, rel_tol=1e-8)
        assert vectors[0] == vectors[3]
        await service.embed(["தமிழ் API"], "RETRIEVAL_DOCUMENT", metrics, owner="meeting-A")
        assert len(client.calls) == 2 and metrics.embedding_cache_hits == 1
        await service.embed(["தமிழ் API"], "RETRIEVAL_QUERY", metrics)
        assert len(client.calls) == 3 and client.calls[-1]["config"].task_type == "RETRIEVAL_QUERY"
        await service.embed(["தமிழ் API"], "RETRIEVAL_QUERY", metrics)
        assert len(client.calls) == 3
        assert metrics.embedding_api_calls == 3 and not metrics.embedding_usage_available
    asyncio.run(exercise())


def test_model_dimensions_and_scope_partition_cache_keys(embedding_setup):
    settings, repository, client, service = embedding_setup
    async def exercise():
        for partition in ("project-A", "project-B"):
            await service.embed(["same text"], "RETRIEVAL_DOCUMENT", RagMetrics(), owner=partition, partition=partition)
        assert len(client.calls) == 2
        replacement = GeminiEmbeddingService(settings.model_copy(update={"gemini_embedding_model": "explicit-other-model"}), repository, client)
        await replacement.embed(["same text"], "RETRIEVAL_DOCUMENT", RagMetrics(), owner="project-A", partition="project-A")
        assert len(client.calls) == 3 and client.calls[-1]["model"] == "explicit-other-model"
    asyncio.run(exercise())


@pytest.mark.parametrize("vector", [[0] * 768, [float("nan")] * 768, [1] * 2])
def test_invalid_vectors_are_rejected(embedding_setup, vector):
    with pytest.raises(EmbeddingError):
        embedding_setup[-1].validate_vector(vector)


def test_unavailable_model_is_reported_without_switching(embedding_setup):
    settings, repository, client, service = embedding_setup
    client.error = errors.ClientError(404, {"error": {"code": 404, "message": "model unavailable"}})
    with pytest.raises(EmbeddingError, match="unavailable"):
        asyncio.run(service.embed(["text"], "RETRIEVAL_QUERY", RagMetrics()))
    assert len(client.calls) == 1 and client.calls[0]["model"] == "gemini-embedding-001"


def test_rate_limit_is_bounded_and_mocked(embedding_setup, monkeypatch):
    settings, repository, client, service = embedding_setup
    client.error = errors.ClientError(429, {"error": {"code": 429, "message": "quota"}})
    delays = []
    async def no_wait(delay):
        delays.append(delay)
    monkeypatch.setattr("app.embeddings.gemini_embedding_service.asyncio.sleep", no_wait)
    with pytest.raises(EmbeddingError):
        asyncio.run(service.embed(["text"], "RETRIEVAL_QUERY", RagMetrics()))
    assert len(client.calls) == 3 and delays == [10, 10]
