import type { TranscriptSegment } from "../types/intelligence";
import { unwrapObject } from "./format";
/** The transcription response has no normalized server IDs. Local row refs are labelled as such. */
export function normalizeReturnedTranscript(value: unknown): TranscriptSegment[] {
  const response = unwrapObject(value); const raw = response.raw_result && typeof response.raw_result === "object" ? response.raw_result as Record<string, unknown> : response;
  const diarized = raw.diarized_transcript as { entries?: Record<string, unknown>[] } | undefined;
  if (Array.isArray(diarized?.entries)) return diarized.entries.flatMap((entry, i) => typeof entry.transcript === "string" && entry.transcript.trim() ? [{ segment_id: typeof entry.segment_id === "string" ? entry.segment_id : `Local transcript row ${i + 1}`, speaker: entry.speaker_id == null ? null : `Speaker ${String(entry.speaker_id)}`, start_time: typeof entry.start_time_seconds === "number" ? entry.start_time_seconds : null, end_time: typeof entry.end_time_seconds === "number" ? entry.end_time_seconds : null, text: entry.transcript }] : []);
  return typeof raw.transcript === "string" && raw.transcript.trim() ? [{ segment_id: "Local transcript", speaker: null, start_time: null, end_time: null, text: raw.transcript }] : [];
}
