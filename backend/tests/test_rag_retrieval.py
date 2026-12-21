import asyncio
from uuid import uuid4

import pytest

from app.core.config import Settings
from app.embeddings.gemini_embedding_service import GeminiEmbeddingService
from app.rag.keyword_search import tokenize
from app.rag.metadata import metadata_from_source
from app.rag.reciprocal_rank_fusion import reciprocal_rank_fusion
from app.repositories.rag_repository import RagRepository
from app.schemas.meeting_rag import AccessScope, AskRequest, RagFilters, SearchHit, SearchRequest
from app.services.meeting_rag_service import MeetingRagService
from tests.rag_fakes import FakeGeminiClient, FakeGroq, FakeVectors
from tests.test_meeting_intelligence import sarvam


def make_service(tmp_path):
    settings = Settings(_env_file=None, app_env="test", rag_storage_dir=tmp_path / "rag",
        sarvam_batch_output_dir=tmp_path / "transcripts", intelligence_storage_dir=tmp_path / "reports",
        embedding_dimension=768, gemini_api_key=None, groq_api_key=None)
    repository = RagRepository(settings.rag_storage_path)
    client, vectors, llm = FakeGeminiClient(), FakeVectors(), FakeGroq()
    embeddings = GeminiEmbeddingService(settings, repository, client)
    service = MeetingRagService(settings, repository, embeddings, vectors, lambda config: llm)
    return service, client, vectors, llm


async def index_fixture(service, text="Dashboard API delivery is Friday.", project="A", organization="org-1", meeting_date="2026-12-15"):
    bot_id = str(uuid4())
    raw = sarvam(text)
    raw["meeting_metadata"] = {"project_id": project, "organization_id": organization, "meeting_date": meeting_date, "title": "Delivery planning"}
    service.indexing.transcripts.save(bot_id, raw)
    job, accepted = service.indexing.submit(bot_id, AccessScope())
    assert accepted
    await service.indexing.tasks[bot_id]
    assert service.repository.job(bot_id).status == "completed"
    return bot_id


def test_bm25_unicode_exact_ids_and_scope_before_ranking(tmp_path):
    async def exercise():
        service, client, vectors, llm = make_service(tmp_path)
        a = await index_fixture(service, "தமிழ் dashboard REQ-001 API", project="A")
        b = await index_fixture(service, "தமிழ் dashboard API API API", project="B", organization="org-2")
        assert "தமிழ்" in tokenize("தமிழ் dashboard API")
        hits = service.repository.keyword_search("தமிழ் REQ-001", AccessScope(organization_id="org-1", project_ids=["A"]), RagFilters(), 10)
        assert hits and {hit.chunk.bot_id for hit in hits} == {a}
        with pytest.raises(PermissionError):
            service.repository.keyword_search("API", AccessScope(project_ids=["A"]), RagFilters(project_id="B"), 10)
        filtered = service.repository.keyword_search("API", AccessScope(), RagFilters(speakers=["Speaker 99"]), 10)
        assert filtered == []
        await service.close()
    asyncio.run(exercise())


def test_rrf_dedup_preserves_channel_scores_and_single_channel(tmp_path):
    async def exercise():
        service, _, _, _ = make_service(tmp_path)
        await index_fixture(service)
        chunks = service.repository.keyword_search("dashboard", AccessScope(), RagFilters(), 10)
        chunk = chunks[0].chunk
        semantic = [SearchHit(chunk=chunk, semantic_score=.9)]
        keyword = [SearchHit(chunk=chunk, keyword_score=2)]
        fused = reciprocal_rank_fusion(semantic, keyword, 60)
        assert len(fused) == 1 and fused[0].rrf_score == pytest.approx(2 / 61)
        assert fused[0].semantic_score == .9 and fused[0].keyword_score == 2
        assert reciprocal_rank_fusion([], keyword)[0].rrf_score == pytest.approx(1 / 61)
        await service.close()
    asyncio.run(exercise())


def test_index_idempotency_embedding_reuse_and_partial_failure_recovery(tmp_path):
    async def exercise():
        service, client, vectors, llm = make_service(tmp_path)
        bot_id = await index_fixture(service)
        calls = len(client.calls)
        job, accepted = service.indexing.submit(bot_id, AccessScope())
        assert not accepted and job.status == "completed" and len(client.calls) == calls
        service.indexing.submit(bot_id, AccessScope(), force=True)
        await service.indexing.tasks[bot_id]
        assert len(client.calls) == calls
        old_manifest = service.repository.manifest(bot_id, AccessScope())
        raw = service.indexing.transcripts.load(bot_id)
        raw["diarized_transcript"]["entries"][0]["transcript"] = "A changed API deadline is Monday."
        service.indexing.transcripts.save(bot_id, raw)
        vectors.fail_upsert = True
        service.indexing.submit(bot_id, AccessScope())
        await service.indexing.tasks[bot_id]
        assert service.repository.job(bot_id).status == "failed"
        assert service.repository.manifest(bot_id, AccessScope())["revision"] == old_manifest["revision"]
        vectors.fail_upsert = False
        calls_after_partial = len(client.calls)
        service.indexing.submit(bot_id, AccessScope())
        await service.indexing.tasks[bot_id]
        assert service.repository.job(bot_id).status == "completed" and len(client.calls) == calls_after_partial
        assert service.repository.manifest(bot_id, AccessScope())["revision"] != old_manifest["revision"]
        await service.close()
    asyncio.run(exercise())


def test_graph_answer_cache_search_no_groq_and_zero_call_empty_path(tmp_path):
    async def exercise():
        service, client, vectors, llm = make_service(tmp_path)
        empty = await service.run(AskRequest(question="Missing meeting?"), AccessScope())
        assert empty.status == "insufficient_evidence" and client.calls == [] and llm.calls == []
        await index_fixture(service)
        request = AskRequest(question="When is dashboard API delivery?")
        first = await service.run(request, AccessScope())
        assert first.status == "answered" and first.citations and len(llm.calls) == 1
        assert first.metrics.llm_api_calls == 1 and first.metrics.input_tokens == 20
        calls = len(client.calls)
        second = await service.run(request, AccessScope())
        assert second.metrics.answer_cache_hit and len(llm.calls) == 1 and len(client.calls) == calls
        assert second.metrics.llm_api_calls == second.metrics.input_tokens == 0
        searched = await service.run(SearchRequest(question=request.question), AccessScope(), "search")
        assert searched.results and searched.metrics.retrieval_cache_hit and len(llm.calls) == 1
        await service.close()
    asyncio.run(exercise())


def test_no_relevant_hits_never_calls_groq_and_citations_are_not_repaired(tmp_path):
    async def exercise():
        service, client, vectors, llm = make_service(tmp_path)
        await index_fixture(service)
        vectors.return_empty = True
        absent = await service.run(AskRequest(question="zyxwv unmatchedterm"), AccessScope())
        assert absent.status == "insufficient_evidence" and len(llm.calls) == 0
        vectors.return_empty = False
        llm.invalid = True
        rejected = await service.run(AskRequest(question="dashboard API"), AccessScope())
        assert rejected.status == "insufficient_evidence" and not rejected.citations
        assert len(llm.calls) == 1  # No repair generation after citation rejection.
        await service.close()
    asyncio.run(exercise())


def test_cache_scope_isolation_deletion_and_failed_cloud_delete_tombstone(tmp_path):
    async def exercise():
        service, client, vectors, llm = make_service(tmp_path)
        bot_id = await index_fixture(service, project="A")
        a, b = AccessScope(project_ids=["A"]), AccessScope(project_ids=["B"])
        request = AskRequest(question="dashboard API")
        answer = await service.run(request, a)
        assert answer.status == "answered"
        isolated = await service.run(request, b)
        assert isolated.status == "insufficient_evidence" and len(llm.calls) == 1
        with pytest.raises(PermissionError):
            await service.indexing.delete(bot_id, b)
        vectors.fail_delete = True
        with pytest.raises(VectorStoreError):
            await service.indexing.delete(bot_id, a)
        assert service.repository.manifest_keys(a, RagFilters()) == []
        assert (await service.run(request, a)).status == "insufficient_evidence"
        vectors.fail_delete = False
        await service.indexing.delete(bot_id, a)
        assert not service.repository.manifest(bot_id, a, active_only=False)
        assert service.indexing.transcripts.load(bot_id)  # Sources preserved.
        await service.close()
    from app.rag.vector_store import VectorStoreError
    asyncio.run(exercise())
