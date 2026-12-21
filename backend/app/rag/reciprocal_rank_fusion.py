"""RRF combines ranks; cosine, BM25 and fused scores retain distinct meanings."""

from app.schemas.meeting_rag import SearchHit


def reciprocal_rank_fusion(semantic, keyword, k=60, limit=15):
    if k < 1:
        raise ValueError("RRF k must be positive")
    merged = {}
    for hits in (semantic, keyword):
        seen = set()
        for rank, hit in enumerate(hits, start=1):
            key = hit.chunk.chunk_id
            if key in seen:
                continue
            seen.add(key)
            if key not in merged:
                merged[key] = SearchHit(chunk=hit.chunk)
            item = merged[key]
            item.rrf_score += 1 / (k + rank)
            if hit.semantic_score is not None:
                item.semantic_score = hit.semantic_score
            if hit.keyword_score is not None:
                item.keyword_score = hit.keyword_score
    return sorted(merged.values(), key=lambda hit: (-hit.rrf_score, hit.chunk.chunk_id))[:limit]
