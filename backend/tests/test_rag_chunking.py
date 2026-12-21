import json
from pathlib import Path
from uuid import uuid4

import pytest

from app.core.config import Settings
from app.rag.chunking import RagChunker
from app.rag.metadata import metadata_from_source
from app.services.transcript_preprocessing_service import TranscriptPreprocessingService, token_bound
from tests.test_meeting_intelligence import sarvam


@pytest.mark.parametrize("text", ["நாளைக்குள் dashboard API முடிக்கிறேன். " * 15, "Dashboard API will be ready Friday. " * 20, "Naan API Friday-kulla mudichiduven. " * 20, "मैं API शुक्रवार तक पूरा करूँगा। " * 20])
def test_multilingual_chunking_deterministic_lossless_and_timestamp_aware(text):
    settings = Settings(_env_file=None, rag_chunk_size_tokens=400, rag_chunk_overlap_tokens=0)
    normalized = TranscriptPreprocessingService().normalize(sarvam(text))
    metadata = metadata_from_source(str(uuid4()), normalized)
    chunks, revision = RagChunker(settings).build(normalized, None, metadata)
    again, same_revision = RagChunker(settings).build(normalized, None, metadata)
    assert len(chunks) > 1 and len({chunk.chunk_id for chunk in chunks}) == len(chunks)
    assert [chunk.chunk_id for chunk in chunks] == [chunk.chunk_id for chunk in again] and revision == same_revision
    assert "".join(chunk.content for chunk in chunks) == normalized.segments[0].text
    assert all(token_bound(chunk.content) <= 400 for chunk in chunks)
    assert all(chunk.segment_ids == [normalized.segments[0].segment_id] and chunk.start_time == 0 and chunk.end_time == 5 for chunk in chunks)


def test_actual_existing_tamil_sarvam_transcript_stays_local():
    root = Path(__file__).resolve().parents[1]
    path = root / "data/transcripts/0632c626-d80b-458f-b00e-9ca9e4692fe9/0c205d4e-f47f-42a7-ba2d-b1f33436bcf9.flac.json"
    if not path.is_file():
        pytest.skip("Local user's existing transcript is not distributed with the source tree")
    raw = json.loads(path.read_text(encoding="utf-8"))
    normalized = TranscriptPreprocessingService().normalize(raw)
    assert len(normalized.segments) == 18
    assert len({segment.speaker for segment in normalized.segments}) == 2
    assert normalized.language_code == "ta-IN" and normalized.original_transcript == raw
    chunks, _ = RagChunker(Settings(_env_file=None)).build(normalized, None, metadata_from_source(path.name.split(".")[0], normalized))
    assert {source.segment_id for chunk in chunks for source in chunk.evidence} == {segment.segment_id for segment in normalized.segments}


def test_missing_speaker_timestamp_and_meeting_boundaries():
    normalized = TranscriptPreprocessingService().normalize({"transcript": "Plain transcript without speaker metadata."})
    chunker = RagChunker(Settings(_env_file=None))
    first, _ = chunker.build(normalized, None, metadata_from_source(str(uuid4()), normalized))
    second, _ = chunker.build(normalized, None, metadata_from_source(str(uuid4()), normalized))
    assert first[0].speakers == [] and first[0].start_time is None
    assert first[0].chunk_id != second[0].chunk_id
