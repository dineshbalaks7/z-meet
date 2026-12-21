"""Reject unsupported claims without another LLM call; canonicalize source metadata."""

from app.schemas.meeting_rag import AnswerClaim, RagAnswer, RagCitation


def validate_answer(generated, hits, repository, scope, filters, version):
    if not generated.sufficient:
        return RagAnswer(knowledge_version=version)
    index = {hit.chunk.chunk_id: hit.chunk for hit in hits}
    # Rehydrate authorization and active revision at the point of validation.
    active = repository.get_chunks(list(index), scope, filters)
    claims, warnings = [], []
    for claim in generated.claims:
        valid, invalid = [], False
        for citation in claim.citations:
            chunk = active.get(citation.chunk_id)
            if chunk is None or citation.meeting_id != chunk.meeting_id or citation.bot_id != chunk.bot_id:
                invalid = True
                break
            if citation.source_type != chunk.source_type or citation.meeting_title != chunk.meeting_title or citation.meeting_date != chunk.meeting_date:
                invalid = True
                break
            if not citation.segment_ids or not set(citation.segment_ids) <= set(chunk.segment_ids) or not citation.evidence.strip():
                invalid = True
                break
            # A citation quotes one source turn. Multiple segment IDs require each
            # to contain that same exact quote, rather than inventing concatenations.
            for segment_id in citation.segment_ids:
                original = repository.segment(chunk.bot_id, segment_id)
                exposed = [source for source in index[chunk.chunk_id].evidence if source.segment_id == segment_id]
                if original is None or citation.evidence not in original.text or not any(citation.evidence in source.quote for source in exposed):
                    invalid = True
                    break
                if citation.speaker != original.speaker or citation.start_time != original.start_time or citation.end_time != original.end_time:
                    invalid = True
                    break
            if invalid:
                break
            valid.append(RagCitation(**citation.model_dump()))
        if not claim.text.strip() or invalid or not valid:
            warnings.append("A claim with missing or invalid source citations was removed.")
            continue
        claims.append(AnswerClaim(text=claim.text, citations=valid))
    if not claims:
        return RagAnswer(knowledge_version=version, warnings=list(dict.fromkeys(warnings)))
    citations = {}
    for claim in claims:
        for citation in claim.citations:
            key = (citation.chunk_id, tuple(citation.segment_ids), citation.evidence)
            citations[key] = citation
    return RagAnswer(answer="\n".join(claim.text for claim in claims), claims=claims,
        citations=list(citations.values()), status="answered", knowledge_version=version,
        verification_status="citation_matched",
        warnings=list(dict.fromkeys(warnings)))
