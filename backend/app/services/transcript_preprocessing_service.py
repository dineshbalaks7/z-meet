"""Adapter for the inspected Sarvam Batch diarized_transcript.entries output."""

import hashlib
import json
import math
import re
from dataclasses import dataclass
from typing import Any

from app.schemas.transcript import NormalizedTranscript, TranscriptSegment


def token_bound(value: str) -> int:
    """Conservative token upper bound for byte-based BPE, including GPT-OSS.

    Counts UTF-8 bytes rather than assuming English words/token. This is safe for
    Tamil, Hindi and code switching and needs no tokenizer download at runtime.
    It intentionally overestimates tokens; provider usage is recorded separately.
    """
    return len(value.encode("utf-8"))


@dataclass
class TranscriptChunk:
    index: int
    segments: list[TranscriptSegment]

    def payload(self) -> list[dict]:
        return [segment.model_dump() for segment in self.segments]


class TranscriptPreprocessingService:
    def normalize(self, raw: dict[str, Any]) -> NormalizedTranscript:
        if not isinstance(raw, dict):
            raise ValueError("Transcript JSON must be an object")
        # Supports the saved Sarvam JSON and the existing service's response wrapper.
        source = raw.get("raw_result", raw)
        if not isinstance(source, dict):
            raise ValueError("Invalid raw_result transcript object")
        diarized = source.get("diarized_transcript")
        entries = diarized.get("entries", []) if isinstance(diarized, dict) else []
        if not isinstance(entries, list):
            raise ValueError("Sarvam diarized entries must be a list")
        warnings = []
        segments = []
        for index, entry in enumerate(entries):
            if not isinstance(entry, dict):
                raise ValueError("Invalid Sarvam diarized entry")
            text = entry.get("transcript")
            if not isinstance(text, str) or not text.strip():
                continue
            # Only trim surrounding whitespace. Evidence always uses original text.
            text = text.strip()
            times = []
            for key in ("start_time_seconds", "end_time_seconds"):
                value = entry.get(key)
                if value is not None and (
                    isinstance(value, bool) or not isinstance(value, (int, float))
                    or not math.isfinite(value) or value < 0
                ):
                    warnings.append(f"Entry {index}: invalid {key} omitted")
                    value = None
                times.append(value)
            if all(value is not None for value in times) and times[1] < times[0]:
                warnings.append(f"Entry {index}: reversed timestamps omitted")
                times = [None, None]
            speaker_id = entry.get("speaker_id")
            speaker = f"Speaker {speaker_id}" if speaker_id is not None else None
            identity = json.dumps([index, speaker, *times, text], ensure_ascii=False)
            suffix = hashlib.sha256(identity.encode()).hexdigest()[:10]
            segments.append(TranscriptSegment(
                segment_id=f"SEG-{index + 1:06d}-{suffix}", speaker=speaker,
                start_time=times[0], end_time=times[1], text=text,
            ))
        if not segments:
            text = source.get("transcript")
            if not isinstance(text, str) or not text.strip():
                raise ValueError("Completed transcript contains no speech")
            # Splitting on existing lines preserves exact evidence and stable IDs.
            for index, line in enumerate(text.splitlines()):
                if line.strip():
                    suffix = hashlib.sha256(f"{index}:{line.strip()}".encode()).hexdigest()[:10]
                    segments.append(TranscriptSegment(
                        segment_id=f"SEG-{index + 1:06d}-{suffix}", text=line.strip(),
                    ))
            warnings.append("Speaker labels and timestamps unavailable for plain transcript")
        metadata = raw.get("meeting_metadata", {})
        if not isinstance(metadata, dict):
            metadata = {}
        return NormalizedTranscript(
            segments=segments, original_transcript=raw,
            language_code=source.get("language_code"), metadata=metadata, warnings=warnings,
        )

    def chunk(self, transcript: NormalizedTranscript, budget: int, overlap: int, measure=token_bound) -> list[TranscriptChunk]:
        if budget <= 0 or not 0 <= overlap < budget:
            raise ValueError("Invalid transcript chunk budget")
        chunks = []
        current = []
        used = 2
        # An unusually long speaker turn may span multiple chunks. All excerpts
        # retain its ORIGINAL ID, speaker and whole-turn timestamps (no interpolation).
        # The full turn remains unchanged in NormalizedTranscript.
        prepared = []
        for original in transcript.segments:
            if measure(original.model_dump_json()) + 4 <= budget:
                prepared.append(original)
                continue
            remaining = original.text
            while remaining:
                low, high = 1, len(remaining)
                best = 0
                while low <= high:
                    middle = (low + high) // 2
                    excerpt = original.model_copy(update={"text": remaining[:middle]})
                    if measure(excerpt.model_dump_json()) + 4 <= budget:
                        best, low = middle, middle + 1
                    else:
                        high = middle - 1
                if not best:
                    raise ValueError("Chunk budget cannot fit segment metadata")
                if best < len(remaining):
                    boundaries = list(re.finditer(r"\s+", remaining[:best]))
                    if boundaries and boundaries[-1].end() > best // 2:
                        best = boundaries[-1].end()
                prepared.append(original.model_copy(update={"text": remaining[:best]}))
                remaining = remaining[best:]
        for segment in prepared:
            size = measure(segment.model_dump_json()) + 2
            if size + 2 > budget:
                raise ValueError("Segment cannot fit configured chunk budget")
            if current and used + size > budget:
                chunks.append(TranscriptChunk(len(chunks), current))
                tail = []
                tail_size = 2
                for previous in reversed(current):
                    previous_size = measure(previous.model_dump_json()) + 2
                    if tail_size + previous_size > overlap or tail_size + previous_size + size > budget:
                        break
                    tail.insert(0, previous)
                    tail_size += previous_size
                current, used = tail, tail_size
            current.append(segment)
            used += size
        if current:
            chunks.append(TranscriptChunk(len(chunks), current))
        return chunks
