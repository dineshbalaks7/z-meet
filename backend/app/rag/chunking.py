"""Speaker/time-aware transcript chunks and provenance-checked structured units."""

import json
import re
from uuid import NAMESPACE_URL, uuid5

from app.rag.metadata import digest
from app.schemas.meeting_intelligence import Evidence
from app.schemas.meeting_rag import KnowledgeChunk, SourceType
from app.services.transcript_preprocessing_service import token_bound

ITEM_SECTIONS = {
    "requirements": ("requirement", "requirement_id"),
    "action_items": ("action_item", "action_id"), "decisions": ("decision", "decision_id"),
    "decision_proposals": ("decision_proposal", "decision_id"), "risks": ("risk", "risk_id"),
    "commitments": ("commitment", "commitment_id"),
    "unanswered_questions": ("unanswered_question", "question_id"), "ambiguities": ("ambiguity", "ambiguity_id"),
}
CHUNK_VERSION = "rag-chunks-v1"


def split_text(text, budget):
    """Split only oversized statements, preserving every original character."""
    while text:
        if token_bound(text) <= budget:
            yield text
            return
        low, high, best = 1, len(text), 0
        while low <= high:
            middle = (low + high) // 2
            if token_bound(text[:middle]) <= budget:
                best, low = middle, middle + 1
            else:
                high = middle - 1
        if not best:
            raise ValueError("Chunk budget cannot fit one character")
        boundary = list(re.finditer(r"\s+", text[:best]))
        if boundary and boundary[-1].end() > best // 2:
            best = boundary[-1].end()
        yield text[:best]
        text = text[best:]


class RagChunker:
    def __init__(self, settings):
        self.settings = settings

    def _chunk(self, metadata, source_type, content, evidence, item_id=None, confirmation=None, verification=None, source_position=None):
        identity = [CHUNK_VERSION, metadata.model_dump(mode="json"), source_type, item_id, content, [e.model_dump() for e in evidence], confirmation, verification, source_position]
        content_hash = digest(identity)
        return KnowledgeChunk(
            **metadata.model_dump(), chunk_id=str(uuid5(NAMESPACE_URL, content_hash)),
            source_type=source_type, source_item_id=item_id, content=content, content_hash=content_hash,
            speakers=list(dict.fromkeys(e.speaker for e in evidence if e.speaker)),
            start_time=min((e.start_time for e in evidence if e.start_time is not None), default=None),
            end_time=max((e.end_time for e in evidence if e.end_time is not None), default=None),
            segment_ids=list(dict.fromkeys(e.segment_id for e in evidence)), evidence=evidence,
            confirmation_status=confirmation, verification_status=verification,
            embedding_model=self.settings.gemini_embedding_model, embedding_dimension=self.settings.embedding_dimension,
        )

    def build(self, normalized, report, metadata):
        budget, overlap = self.settings.rag_chunk_size_tokens, self.settings.rag_chunk_overlap_tokens
        chunks, current, used = [], [], 0
        for segment in normalized.segments:
            for piece in split_text(segment.text, budget):
                source = Evidence(segment_id=segment.segment_id, quote=piece, speaker=segment.speaker, start_time=segment.start_time, end_time=segment.end_time)
                gap = current and current[-1].end_time is not None and source.start_time is not None and source.start_time - current[-1].end_time > 120
                if current and (used + token_bound(piece) + 1 > budget or gap):
                    chunks.append(self._chunk(metadata, SourceType.transcript, "\n".join(e.quote for e in current), current, source_position=len(chunks)))
                    tail, tail_size = [], 0
                    if not gap:
                        for entry in reversed(current):
                            size = token_bound(entry.quote) + 1
                            if tail_size + size > overlap or tail_size + size + token_bound(piece) + 1 > budget:
                                break
                            tail.insert(0, entry)
                            tail_size += size
                    current, used = tail, tail_size
                current.append(source)
                used += token_bound(piece) + 1
        if current:
            chunks.append(self._chunk(metadata, SourceType.transcript, "\n".join(e.quote for e in current), current, source_position=len(chunks)))
        if report:
            source_index = {segment.segment_id: segment for segment in normalized.segments}
            items = [("summary", None, report.summary)]
            for section, (source_type, id_field) in ITEM_SECTIONS.items():
                items.extend((source_type, getattr(item, id_field), item) for item in getattr(report, section))
            for source_type, item_id, item in items:
                if item.verification_status != "evidence_matched" or not item.evidence:
                    continue  # Existing unverified intelligence is never upgraded by indexing.
                valid = []
                for quote in item.evidence:
                    segment = source_index.get(quote.segment_id)
                    if segment and quote.quote in segment.text and quote.speaker in (None, segment.speaker) and quote.start_time in (None, segment.start_time) and quote.end_time in (None, segment.end_time):
                        valid.append(Evidence(segment_id=segment.segment_id, quote=quote.quote, speaker=segment.speaker, start_time=segment.start_time, end_time=segment.end_time))
                if len(valid) != len(item.evidence):
                    continue  # Stale report/source mismatch is not trusted evidence.
                confirmation = getattr(item, "confirmation_status", None)
                if source_type == "decision" and confirmation != "confirmed":
                    source_type = "decision_proposal"
                data = item.model_dump(mode="json", exclude={"evidence", "validation_notes", "verification_status"}, exclude_none=True)
                content = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
                # Each item stays one logical unit unless it exceeds the embedding budget.
                for piece in split_text(content, budget):
                    chunks.append(self._chunk(metadata, source_type, piece, valid, item_id, confirmation, item.verification_status))
        unique = {chunk.chunk_id: chunk for chunk in chunks}
        revision = digest([CHUNK_VERSION, self.settings.gemini_embedding_model, self.settings.embedding_dimension, [chunk.content_hash for chunk in unique.values()]])
        for chunk in unique.values():
            chunk.revision = revision
        return list(unique.values()), revision
