"""Lossless Sarvam input and stable, evidence-addressable transcript segments."""

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator


class TranscriptSegment(BaseModel):
    model_config = ConfigDict(extra="forbid")
    segment_id: str
    speaker: str | None = None
    start_time: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    end_time: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    text: str = Field(min_length=1)

    @model_validator(mode="after")
    def ordered_times(self):
        if self.start_time is not None and self.end_time is not None:
            if self.end_time < self.start_time:
                raise ValueError("Segment end precedes start")
        return self


class NormalizedTranscript(BaseModel):
    segments: list[TranscriptSegment]
    original_transcript: dict[str, Any]
    language_code: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)
