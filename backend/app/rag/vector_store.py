"""Local or remote Qdrant server adapter; never recreates mismatched collections."""

import asyncio
import ipaddress
from contextlib import contextmanager
from contextvars import ContextVar
from urllib.parse import urlparse
from uuid import NAMESPACE_URL, uuid5

import httpx
from qdrant_client import AsyncQdrantClient, models
from qdrant_client.http.exceptions import ResponseHandlingException, UnexpectedResponse


class VectorStoreError(RuntimeError):
    pass


class QdrantVectorStore:
    def __init__(self, settings, client=None):
        self.settings = settings
        self._client = client
        self._ready = False
        self._lock = asyncio.Lock()
        self.api_calls = 0
        self._metrics = ContextVar("qdrant_request_metrics", default=None)

    @contextmanager
    def measure(self, metrics):
        token = self._metrics.set(metrics)
        try:
            yield
        finally:
            self._metrics.reset(token)

    @property
    def client(self):
        if self._client is None:
            self._client = AsyncQdrantClient(**self._client_options())
        return self._client

    @property
    def configured(self):
        try:
            self._client_options()
        except VectorStoreError:
            return False
        return True

    def _client_options(self):
        try:
            parsed = urlparse(self.settings.qdrant_url)
            hostname = parsed.hostname
            port = parsed.port
        except ValueError:
            raise VectorStoreError("Configure a valid QDRANT_URL") from None

        key = self.settings.qdrant_api_key
        api_key = key.get_secret_value().strip() if key else ""
        try:
            is_loopback = hostname == "localhost" or bool(hostname and ipaddress.ip_address(hostname).is_loopback)
        except ValueError:
            is_loopback = False
        if not hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise VectorStoreError("Configure a valid QDRANT_URL without credentials or URL parameters")
        if parsed.scheme == "http" and not is_loopback:
            raise VectorStoreError("HTTP QDRANT_URL is allowed only for a local loopback server")
        if parsed.scheme not in ("http", "https") or (parsed.scheme == "https" and not is_loopback and not api_key):
            raise VectorStoreError("Configure an HTTPS QDRANT_URL and QDRANT_API_KEY for Qdrant Cloud")

        options = {
            "url": self.settings.qdrant_url,
            "timeout": self.settings.embedding_timeout,
            "prefer_grpc": False,
            "check_compatibility": False,
        }
        if api_key:
            options["api_key"] = api_key
        return options

    async def _call(self, operation, **kwargs):
        for attempt in range(3):
            try:
                client = self.client
                self.api_calls += 1
                metrics = self._metrics.get()
                if metrics is not None:
                    metrics.qdrant_api_calls += 1
                return await asyncio.wait_for(getattr(client, operation)(**kwargs), self.settings.embedding_timeout)
            except UnexpectedResponse as error:
                if error.status_code not in (408, 429, 500, 502, 503, 504) or attempt == 2:
                    raise VectorStoreError("Qdrant operation failed; check collection, credentials and quota") from None
            except (httpx.TransportError, ResponseHandlingException, asyncio.TimeoutError):
                if attempt == 2:
                    raise VectorStoreError("Qdrant operation timed out or could not connect") from None
            await asyncio.sleep(min(2 ** attempt, 10))

    async def ensure_collection(self, create=False):
        async with self._lock:
            if self._ready:
                return
            collection = self.settings.qdrant_collection
            exists = await self._call("collection_exists", collection_name=collection)
            if not exists:
                if not create:
                    raise VectorStoreError("Qdrant collection does not exist; index a meeting first")
                await self._call("create_collection", collection_name=collection,
                    vectors_config=models.VectorParams(size=self.settings.embedding_dimension, distance=models.Distance.COSINE))
            info = await self._call("get_collection", collection_name=collection)
            vectors = info.config.params.vectors
            if isinstance(vectors, dict) or vectors is None or vectors.size != self.settings.embedding_dimension or vectors.distance != models.Distance.COSINE:
                raise VectorStoreError("Existing Qdrant collection dimension/distance mismatch; it was not modified or recreated")
            for field in ("bot_id", "meeting_id", "organization_id", "project_id", "manifest_key", "source_type", "source_item_id", "speakers", "language", "embedding_model", "meeting_date"):
                if field not in (info.payload_schema or {}):
                    await self._call("create_payload_index", collection_name=collection, field_name=field, field_schema=models.PayloadSchemaType.KEYWORD, wait=True)
            self._ready = True

    async def upsert(self, chunks, vectors):
        if len(chunks) != len(vectors):
            raise VectorStoreError("Chunk/vector counts do not match")
        await self.ensure_collection(create=True)
        points = []
        for chunk, vector in zip(chunks, vectors):
            if len(vector) != self.settings.embedding_dimension:
                raise VectorStoreError("Vector dimension does not match collection")
            payload = chunk.model_dump(mode="json")
            payload["manifest_key"] = chunk.bot_id + ":" + chunk.revision
            point_id = str(uuid5(NAMESPACE_URL, chunk.bot_id + ":" + chunk.revision + ":" + chunk.chunk_id))
            points.append(models.PointStruct(id=point_id, vector=vector, payload=payload))
        for offset in range(0, len(points), 64):
            await self._call("upsert", collection_name=self.settings.qdrant_collection, points=points[offset:offset + 64], wait=True)

    def search_filter(self, manifests, filters):
        must = [models.FieldCondition(key="manifest_key", match=models.MatchAny(any=manifests)),
                models.FieldCondition(key="embedding_model", match=models.MatchValue(value=self.settings.gemini_embedding_model))]
        for field, values in (
            ("source_type", [str(value) for value in filters.source_types]),
            ("speakers", filters.speakers),
        ):
            if values:
                must.append(models.FieldCondition(key=field, match=models.MatchAny(any=values)))
        if filters.language:
            must.append(models.FieldCondition(key="language", match=models.MatchValue(value=filters.language)))
        if filters.requirement_id or filters.action_item_id:
            must.append(models.FieldCondition(key="source_item_id", match=models.MatchValue(value=filters.requirement_id or filters.action_item_id)))
            source = "requirement" if filters.requirement_id else "action_item"
            must.append(models.FieldCondition(key="source_type", match=models.MatchValue(value=source)))
        return models.Filter(must=must)

    async def search(self, vector, manifests, filters, limit):
        if not manifests:
            return []
        await self.ensure_collection()
        # Pagination through filtered top-k is unnecessary: only k bounded hits are
        # requested. Meeting listing is paginated in the authoritative repository.
        response = await self._call("query_points", collection_name=self.settings.qdrant_collection,
            query=vector, query_filter=self.search_filter(manifests, filters), limit=limit,
            with_payload=True, with_vectors=False, score_threshold=self.settings.rag_min_cosine_similarity)
        return [(hit.payload.get("chunk_id"), hit.score) for hit in response.points if hit.payload and hit.payload.get("chunk_id")]

    async def update_meeting_metadata(self, bot_id, old_revision, revision, metadata):
        selector = models.Filter(must=[
            models.FieldCondition(key="bot_id", match=models.MatchValue(value=bot_id)),
            models.FieldCondition(key="revision", match=models.MatchValue(value=old_revision)),
        ])
        await self._call("set_payload", collection_name=self.settings.qdrant_collection,
            payload={**metadata.model_dump(mode="json"), "revision": revision, "manifest_key": bot_id + ":" + revision},
            points=selector, wait=True)

    async def delete_meeting(self, bot_id, keep_revision=None):
        if not await self._call("collection_exists", collection_name=self.settings.qdrant_collection):
            return
        conditions = [models.FieldCondition(key="bot_id", match=models.MatchValue(value=bot_id))]
        must_not = [models.FieldCondition(key="revision", match=models.MatchValue(value=keep_revision))] if keep_revision else None
        await self._call("delete", collection_name=self.settings.qdrant_collection,
            points_selector=models.FilterSelector(filter=models.Filter(must=conditions, must_not=must_not)), wait=True)

    async def close(self):
        if self._client is not None:
            await self._client.close()
