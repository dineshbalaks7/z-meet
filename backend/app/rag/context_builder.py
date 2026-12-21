"""Bounded evidence context; no model call for context assembly or sufficiency."""

import json

from app.schemas.meeting_rag import SourceType
from app.services.transcript_preprocessing_service import token_bound


def build_context(hits, settings):
    records, selected = [], []
    seen_sources = set()
    for hit in hits:
        chunk = hit.chunk
        provenance = tuple((e.segment_id, e.quote) for e in chunk.evidence)
        key = (chunk.bot_id, chunk.source_type, chunk.source_item_id, provenance)
        if key in seen_sources or not chunk.evidence:
            continue
        seen_sources.add(key)
        record = chunk.model_dump(mode="json", exclude={"content_hash", "embedding_model", "embedding_dimension", "revision", "index_version"})
        if token_bound(json.dumps(records + [record], ensure_ascii=False, separators=(",", ":"))) > settings.rag_max_context_tokens:
            continue  # Never truncate a quote and then mislabel it as the original quote.
        records.append(record)
        selected.append(hit)
        if len(records) >= settings.rag_context_top_k:
            break
    return records, selected


def evidence_sufficient(hits, settings):
    # RRF magnitude is NOT a relevance threshold. Inspect the original channels.
    return any(hit.chunk.evidence and (
        (hit.keyword_score is not None and hit.keyword_score > 0)
        or (hit.semantic_score is not None and hit.semantic_score >= settings.rag_min_cosine_similarity)
    ) and (hit.chunk.source_type == SourceType.transcript or hit.chunk.verification_status == "evidence_matched") for hit in hits)
