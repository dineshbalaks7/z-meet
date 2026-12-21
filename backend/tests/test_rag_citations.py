import asyncio
from datetime import date

import pytest

from app.rag.citation_validator import validate_answer
from app.schemas.meeting_rag import AccessScope, AnswerClaim, GeneratedAnswer, RagCitation, RagFilters
from tests.test_rag_retrieval import index_fixture, make_service


@pytest.mark.parametrize("change", [
    {"chunk_id": "foreign-chunk"}, {"segment_ids": ["invented-segment"]},
    {"evidence": "A translated or invented quote."}, {"speaker": "Alice"},
    {"start_time": 900}, {"end_time": 999}, {"meeting_id": "another-meeting"},
    {"meeting_title": "Invented title"}, {"meeting_date": date(2001, 1, 1)},
    {"source_type": "decision"},
])
def test_invalid_citations_remove_the_claim_without_repair(tmp_path, change):
    async def exercise():
        service, client, vectors, llm = make_service(tmp_path)
        await index_fixture(service)
        hits = service.repository.keyword_search("dashboard", AccessScope(), RagFilters(), 5)
        chunk = hits[0].chunk
        source = chunk.evidence[0]
        citation = RagCitation(
            chunk_id=chunk.chunk_id, meeting_id=chunk.meeting_id, bot_id=chunk.bot_id,
            meeting_title=chunk.meeting_title, meeting_date=chunk.meeting_date,
            speaker=source.speaker, start_time=source.start_time, end_time=source.end_time,
            segment_ids=[source.segment_id], evidence=source.quote, source_type=chunk.source_type,
        ).model_copy(update=change)
        generated = GeneratedAnswer(sufficient=True, claims=[AnswerClaim(text="Claim", citations=[citation])])
        result = validate_answer(generated, hits, service.repository, AccessScope(), RagFilters(), "v1")
        assert result.status == "insufficient_evidence" and result.citations == [] and llm.calls == []
        await service.close()
    asyncio.run(exercise())


def test_citations_cannot_reuse_a_different_projects_chunk(tmp_path):
    async def exercise():
        service, _, _, _ = make_service(tmp_path)
        await index_fixture(service, project="A")
        hits = service.repository.keyword_search("dashboard", AccessScope(), RagFilters(), 5)
        source, chunk = hits[0].chunk.evidence[0], hits[0].chunk
        citation = RagCitation(chunk_id=chunk.chunk_id, meeting_id=chunk.meeting_id, bot_id=chunk.bot_id,
            meeting_title=chunk.meeting_title, meeting_date=chunk.meeting_date, speaker=source.speaker,
            start_time=source.start_time, end_time=source.end_time, segment_ids=[source.segment_id],
            evidence=source.quote, source_type=chunk.source_type)
        generated = GeneratedAnswer(sufficient=True, claims=[AnswerClaim(text="Claim", citations=[citation])])
        result = validate_answer(generated, hits, service.repository, AccessScope(project_ids=["B"]), RagFilters(), "v1")
        assert result.status == "insufficient_evidence"
        await service.close()
    asyncio.run(exercise())
