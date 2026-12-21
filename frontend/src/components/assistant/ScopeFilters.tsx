import { useEffect, useRef } from "react";
import { ChevronDown, SlidersHorizontal } from "lucide-react";
import { useWorkspace } from "../../providers/WorkspaceProvider";
import type { RagFilters } from "../../types/intelligence";

export const sourceOptions = [
  ["transcript", "Transcript"],
  ["summary", "Summary"],
  ["requirement", "Requirements"],
  ["action_item", "Action items"],
  ["decision", "Confirmed decisions"],
  ["decision_proposal", "Decision proposals"],
  ["risk", "Risks"],
  ["commitment", "Commitments"],
  ["unanswered_question", "Unanswered questions"],
  ["ambiguity", "Ambiguities"],
];

export function ScopeFilters({
  value,
  onChange,
  lockedBotId,
  disabled = false,
  variant = "default",
}: {
  value: RagFilters;
  onChange: (filters: RagFilters) => void;
  lockedBotId?: string;
  disabled?: boolean;
  variant?: "default" | "chat";
}) {
  const { meetings } = useWorkspace();
  const detailsRef = useRef<HTMLDetailsElement>(null);
  const summaryRef = useRef<HTMLElement>(null);
  const indexed = meetings.filter(m => m.indexed);
  const projects = [
    ...new Set(meetings.flatMap(m => (m.projectId ? [m.projectId] : []))),
  ];

  useEffect(() => {
    function handleOutside(event: MouseEvent) {
      const details = detailsRef.current;
      if (details?.open && !details.contains(event.target as Node)) {
        details.open = false;
      }
    }
    document.addEventListener("mousedown", handleOutside);
    return () => document.removeEventListener("mousedown", handleOutside);
  }, []);

  const set = <K extends keyof RagFilters>(key: K, next: RagFilters[K]) => {
    const normalized =
      Array.isArray(next) && next.length === 0 ? undefined : next || undefined;
    onChange({ ...value, [key]: normalized });
  };

  const activeFilterCount = Object.entries(value).filter(
    ([key, v]) => key !== "bot_ids" && v && (!Array.isArray(v) || v.length)
  ).length;

  return (
    <div className={`scope-controls ${variant === "chat" ? "scope-controls-chat" : ""}`}>
      <div className="scope-primary">
        <span className="scope-dot" aria-hidden="true" />
        <label>
          <span className="sr-only">Meeting scope</span>
          <select
            value={value.bot_ids?.[0] || ""}
            disabled={disabled || !!lockedBotId}
            onChange={event =>
              set("bot_ids", event.target.value ? [event.target.value] : [])
            }
          >
            <option value="">All available indexed meetings</option>
            {lockedBotId && !indexed.some(m => m.botId === lockedBotId) && (
              <option value={lockedBotId}>This meeting</option>
            )}
            {indexed.map(meeting => (
              <option key={meeting.botId} value={meeting.botId}>
                {meeting.title || `Meeting ${meeting.botId.slice(0, 8)}`}
              </option>
            ))}
          </select>
        </label>
        <ChevronDown size={13} aria-hidden="true" />
      </div>
      <details
        ref={detailsRef}
        className="advanced-filters"
        onKeyDown={event => {
          if (event.key === "Escape" && detailsRef.current?.open) {
            event.stopPropagation();
            detailsRef.current.open = false;
            summaryRef.current?.focus();
          }
        }}
      >
        <summary ref={summaryRef} tabIndex={0}>
          <SlidersHorizontal size={14} aria-hidden="true" />
          Filters
          {activeFilterCount > 0 && (
            <span className="filter-active" aria-label="Filters active" />
          )}
        </summary>
        <div className="filter-fields">
          {variant === "chat" && <div className="ask-filter-heading"><div><strong>Refine your sources</strong><p>Applied when you send your next question.</p></div>{activeFilterCount > 0 && <button type="button" disabled={disabled} onClick={() => { onChange(value.bot_ids?.length ? { bot_ids: value.bot_ids } : {}); summaryRef.current?.focus(); }}>Reset filters</button>}</div>}
          <label>
            Project
            {projects.length ? (
              <select
                value={value.project_id || ""}
                disabled={disabled}
                onChange={e => set("project_id", e.target.value)}
              >
                <option value="">All available projects</option>
                {projects.map(project => (
                  <option key={project} value={project}>
                    {project}
                  </option>
                ))}
              </select>
            ) : (
              <input
                placeholder="Exact project ID, if known"
                value={value.project_id || ""}
                disabled={disabled}
                onChange={e => set("project_id", e.target.value)}
              />
            )}
          </label>
          <label>
            Source type
            <select
              value={value.source_types?.[0] || ""}
              disabled={disabled}
              onChange={e =>
                set("source_types", e.target.value ? [e.target.value] : [])
              }
            >
              <option value="">All source types</option>
              {sourceOptions.map(([id, label]) => (
                <option key={id} value={id}>
                  {label}
                </option>
              ))}
            </select>
          </label>
          <label>
            From meeting date
            <input
              type="date"
              value={value.date_from || ""}
              disabled={disabled}
              onChange={e => set("date_from", e.target.value)}
            />
          </label>
          <label>
            To meeting date
            <input
              type="date"
              value={value.date_to || ""}
              disabled={disabled}
              onChange={e => set("date_to", e.target.value)}
            />
          </label>
          <label>
            Speaker
            <input
              placeholder="e.g. Speaker 1"
              value={value.speakers?.[0] || ""}
              disabled={disabled}
              onChange={e =>
                set("speakers", e.target.value ? [e.target.value] : [])
              }
            />
          </label>
          <label>
            Transcript language
            <input
              placeholder="e.g. ta-IN"
              value={value.language || ""}
              disabled={disabled}
              onChange={e => set("language", e.target.value)}
            />
          </label>
        </div>
      </details>
    </div>
  );
}
