import asyncio
from types import SimpleNamespace

import pytest
from qdrant_client import models

from app.core.config import Settings
from app.rag.vector_store import QdrantVectorStore, VectorStoreError
from app.schemas.meeting_rag import RagFilters


class QdrantSDKStub:
    def __init__(self, exists=True, dimension=768, distance=models.Distance.COSINE):
        self.exists, self.dimension, self.distance = exists, dimension, distance
        self.calls = []

    async def collection_exists(self, **kwargs):
        self.calls.append(("exists", kwargs))
        return self.exists

    async def create_collection(self, **kwargs):
        self.calls.append(("create", kwargs))
        self.exists = True
        return True

    async def get_collection(self, **kwargs):
        self.calls.append(("get", kwargs))
        return SimpleNamespace(config=SimpleNamespace(params=SimpleNamespace(vectors=models.VectorParams(size=self.dimension, distance=self.distance))), payload_schema={})

    async def create_payload_index(self, **kwargs):
        self.calls.append(("payload_index", kwargs))
        return True

    async def query_points(self, **kwargs):
        self.calls.append(("query", kwargs))
        return SimpleNamespace(points=[])

    async def delete(self, **kwargs):
        self.calls.append(("delete", kwargs))

    async def close(self):
        pass


@pytest.mark.parametrize("dimension,distance", [(128, models.Distance.COSINE), (768, models.Distance.DOT)])
def test_existing_collection_mismatch_is_not_recreated_or_deleted(dimension, distance):
    sdk = QdrantSDKStub(dimension=dimension, distance=distance)
    service = QdrantVectorStore(Settings(_env_file=None), sdk)
    with pytest.raises(VectorStoreError, match="mismatch"):
        asyncio.run(service.ensure_collection(create=True))
    assert all(name not in ("create", "delete", "payload_index") for name, _ in sdk.calls)


def test_collection_creation_scoped_query_and_meeting_only_deletion():
    async def exercise():
        sdk = QdrantSDKStub(exists=False)
        service = QdrantVectorStore(Settings(_env_file=None), sdk)
        await service.ensure_collection(create=True)
        assert len([name for name, _ in sdk.calls if name == "create"]) == 1
        filters = RagFilters(speakers=["Speaker 1"], source_types=["requirement"], requirement_id="REQ-001")
        await service.search([1.0] * 768, ["bot-1:revision-1"], filters, 15)
        query = [kwargs for name, kwargs in sdk.calls if name == "query"][0]
        serialized = query["query_filter"].model_dump_json()
        assert "bot-1:revision-1" in serialized and "Speaker 1" in serialized and "REQ-001" in serialized
        assert query["score_threshold"] == .35
        await service.delete_meeting("bot-1", keep_revision="revision-1")
        deletion = [kwargs for name, kwargs in sdk.calls if name == "delete"][0]
        assert "bot-1" in deletion["points_selector"].model_dump_json()
        assert deletion["points_selector"].filter.must_not[0].match.value == "revision-1"
    asyncio.run(exercise())


def test_local_qdrant_server_uses_loopback_http_without_api_key(monkeypatch):
    options = {}

    def create_client(**kwargs):
        options.update(kwargs)
        return QdrantSDKStub()

    monkeypatch.setattr("app.rag.vector_store.AsyncQdrantClient", create_client)
    service = QdrantVectorStore(Settings(_env_file=None, qdrant_url="http://127.0.0.1:6333"))

    assert service.configured
    service.client
    assert options["url"] == "http://127.0.0.1:6333"
    assert "api_key" not in options


def test_cloud_qdrant_requires_https_and_api_key(monkeypatch):
    options = {}

    def create_client(**kwargs):
        options.update(kwargs)
        return QdrantSDKStub()

    monkeypatch.setattr("app.rag.vector_store.AsyncQdrantClient", create_client)
    service = QdrantVectorStore(Settings(
        _env_file=None,
        qdrant_url="https://example.qdrant.io",
        qdrant_api_key="test-key",
    ))

    service.client
    assert service.configured
    assert options["api_key"] == "test-key"


def test_non_loopback_http_qdrant_is_rejected():
    service = QdrantVectorStore(Settings(_env_file=None, qdrant_url="http://qdrant.example.com:6333"))

    assert not service.configured
    with pytest.raises(VectorStoreError, match="loopback"):
        _ = service.client
