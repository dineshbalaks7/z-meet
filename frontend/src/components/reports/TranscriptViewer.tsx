import { useEffect, useMemo, useRef, useState } from "react";
import { Check, Clock3 } from "lucide-react";
import type { TranscriptSegment } from "../../types/intelligence";
import { timecode } from "../../lib/format";
import { CopyButton, Empty, SearchInput } from "../ui/Primitives";

export function Highlight({ text, query }: { text: string; query: string }) {
  if (!query.trim()) return <>{text}</>;
  const needle = query.toLocaleLowerCase();
  const lower = text.toLocaleLowerCase();
  const parts = [];
  let start = 0;
  let index = lower.indexOf(needle);
  while (index !== -1) {
    parts.push(
      text.slice(start, index),
      <mark key={index}>{text.slice(index, index + query.length)}</mark>
    );
    start = index + query.length;
    index = lower.indexOf(needle, start);
  }
  parts.push(text.slice(start));
  return <>{parts}</>;
}

export function TranscriptViewer({
  segments,
  selectedId,
  onSelect,
}: {
  segments: TranscriptSegment[];
  selectedId?: string | null;
  onSelect?: (id: string) => void;
}) {
  const [queryState, setQueryState] = useState<{
    scope: string | null | undefined;
    value: string;
  }>({ scope: selectedId, value: "" });
  const [speakerState, setSpeakerState] = useState<{
    scope: string | null | undefined;
    value: string;
  }>({ scope: selectedId, value: "" });
  const [localSelected, setLocalSelected] = useState(selectedId);
  const selectedRef = useRef<HTMLElement | null>(null);

  const selected = selectedId ?? localSelected;
  const query = queryState.scope === selectedId ? queryState.value : "";
  const speaker = speakerState.scope === selectedId ? speakerState.value : "";

  useEffect(() => {
    if (selected && selectedRef.current) {
      try {
        selectedRef.current.scrollIntoView?.({
          block: "center",
          behavior: "instant" as ScrollBehavior,
        });
      } catch {
        /* Ignore in environments without scrollIntoView options support. */
      }
    }
  }, [selected]);

  const speakers = [
    ...new Set(segments.flatMap(s => (s.speaker ? [s.speaker] : []))),
  ];
  const filtered = useMemo(
    () =>
      segments.filter(
        s =>
          (!speaker || s.speaker === speaker) &&
          (!query ||
            s.text.toLocaleLowerCase().includes(query.toLocaleLowerCase()))
      ),
    [segments, query, speaker]
  );

  function chooseSegment(id: string) {
    setLocalSelected(id);
    onSelect?.(id);
  }

  return (
    <section className="transcript-view">
      <div className="section-heading">
        <div>
          <span className="eyebrow">In their own words</span>
          <h2>Every voice, in context.</h2>
        </div>
        <CopyButton
          label="Copy transcript"
          text={segments
            .map(
              s =>
                `${s.speaker || "Unknown speaker"} [${timecode(s.start_time)}]\n${s.text}`
            )
            .join("\n\n")}
        />
      </div>
      <div className="transcript-toolbar">
        <SearchInput
          label="Search transcript"
          placeholder="Find a word or phrase…"
          value={query}
          onChange={e =>
            setQueryState({ scope: selectedId, value: e.target.value })
          }
        />
        <label className="select-field">
          <span className="sr-only">Filter by speaker</span>
          <select
            value={speaker}
            onChange={e =>
              setSpeakerState({ scope: selectedId, value: e.target.value })
            }
          >
            <option value="">All speakers</option>
            {speakers.map(s => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </select>
        </label>
        <span className="small muted">
          {filtered.length} of {segments.length} segments
        </span>
      </div>
      {!filtered.length ? (
        <Empty
          title="No matching conversation"
          description="Try another phrase or choose a different speaker."
        />
      ) : (
        <div className="transcript-list">
          {filtered.map(s => {
            const isSelected = selected === s.segment_id;
            return (
              <article
                ref={
                  isSelected
                    ? node => {
                        selectedRef.current = node;
                      }
                    : undefined
                }
                key={s.segment_id}
                id={`segment-${s.segment_id}`}
                className={`transcript-segment ${
                  isSelected ? "segment-selected" : ""
                }`}
                onClick={() => {
                  const textSelection = window.getSelection?.()?.toString();
                  if (!textSelection) chooseSegment(s.segment_id);
                }}
              >
                <div className="speaker-avatar" aria-hidden="true">
                  {s.speaker?.match(/\d+/)?.[0] || "?"}
                </div>
                <div className="segment-body">
                  <div className="segment-heading">
                    <strong>{s.speaker || "Speaker unavailable"}</strong>
                    <span>
                      <Clock3 size={12} aria-hidden="true" />
                      {timecode(s.start_time)}
                    </span>
                    <button
                      type="button"
                      className="segment-select-btn"
                      aria-pressed={isSelected}
                      aria-label={`Select ${
                        s.speaker || "Unknown speaker"
                      } at ${timecode(s.start_time)}`}
                      onClick={e => {
                        e.stopPropagation();
                        chooseSegment(s.segment_id);
                      }}
                    >
                      {isSelected ? (
                        <>
                          <Check size={12} aria-hidden="true" /> Selected
                        </>
                      ) : (
                        "Select"
                      )}
                    </button>
                  </div>
                  <p>
                    <Highlight text={s.text} query={query} />
                  </p>
                  <div className="transcript-body-footer">
                    <span className="reference-id">{s.segment_id}</span>
                  </div>
                </div>
              </article>
            );
          })}
        </div>
      )}
      <p className="small muted transcript-note">
        Original language preserved. Timestamps refer to the source speaker turn.
      </p>
    </section>
  );
}
