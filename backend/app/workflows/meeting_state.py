"""Typed LangGraph state; only map results use an append reducer."""

import operator
from dataclasses import dataclass
from typing import Annotated, Any, TypedDict

from app.schemas.meeting_intelligence import ExtractionBundle, MeetingIntelligenceReport
from app.schemas.transcript import NormalizedTranscript
from app.services.transcript_preprocessing_service import TranscriptChunk


@dataclass
class ChunkResult:
    index: int
    attempt: int
    bundle: ExtractionBundle
    failures: dict[str, list[str]]
    discarded: int = 0


class MeetingState(TypedDict, total=False):
    bot_id: str
    raw: dict[str, Any]
    normalized: NormalizedTranscript
    chunks: list[TranscriptChunk]
    chunk_results: Annotated[list[ChunkResult], operator.add]
    selected: list[ChunkResult]
    retry_sections: dict[int, list[str]]
    attempt: int
    report: MeetingIntelligenceReport


class ChunkState(TypedDict):
    chunk: TranscriptChunk
    metadata: dict[str, Any]
    attempt: int
    previous: ChunkResult | None
    retry_sections: list[str]
