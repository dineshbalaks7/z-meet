import { useMemo, useRef, useState } from "react";
import { ArrowUpRight, CalendarDays, FileText, Plus, Video } from "lucide-react";
import { Link, useNavigate } from "react-router-dom";
import { duration, formatDate, isUuid } from "../../lib/format";
import { useWorkspace } from "../../providers/WorkspaceProvider";
import { Button } from "../ui/Button";
import {
  Empty,
  ErrorState,
  SearchInput,
  Skeleton,
  StatusBadge,
} from "../ui/Primitives";

export function OpenMeetingForm() {
  const [id, setId] = useState("");
  const [error, setError] = useState("");
  const inputRef = useRef<HTMLInputElement>(null);
  const navigate = useNavigate();

  return (
    <form
      noValidate
      className="open-meeting-form"
      onSubmit={e => {
        e.preventDefault();
        if (!isUuid(id.trim())) {
          setError("Enter a valid bot UUID.");
          inputRef.current?.focus();
          return;
        }
        navigate(`/meetings/${id.trim()}`);
      }}
    >
      <label htmlFor="existing-bot-id" className="field-label">
        Already have a meeting bot ID?
      </label>
      <div>
        <input
          ref={inputRef}
          id="existing-bot-id"
          className="input"
          placeholder="Paste the bot UUID to open its stored report"
          autoCapitalize="none"
          autoCorrect="off"
          spellCheck={false}
          value={id}
          onChange={e => {
            setId(e.target.value);
            setError("");
          }}
          aria-invalid={!!error}
          aria-describedby={error ? "bot-id-error" : undefined}
        />
        <Button type="submit" variant="secondary">
          Open meeting <ArrowUpRight size={14} aria-hidden="true" />
        </Button>
      </div>
      {error && (
        <p className="field-error" role="alert" id="bot-id-error">
          {error}
        </p>
      )}
    </form>
  );
}

export function MeetingList({ compact = false }: { compact?: boolean }) {
  const { meetings, loading, error, refresh } = useWorkspace();
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState("");
  const [sort, setSort] = useState("recent");

  const visible = useMemo(() => {
    const values = meetings.filter(
      m =>
        (!query ||
          `${m.title || "Untitled meeting"} ${m.platform || ""} ${m.botId} ${
            m.projectId || ""
          }`
            .toLocaleLowerCase()
            .includes(query.toLocaleLowerCase())) &&
        (!filter || (filter === "indexed" ? m.indexed : m.reportAvailable))
    );
    if (sort === "title") {
      values.sort((a, b) =>
        (a.title || "Untitled meeting").localeCompare(
          b.title || "Untitled meeting"
        )
      );
    } else if (sort === "date") {
      values.sort((a, b) =>
        (b.meetingDate || "").localeCompare(a.meetingDate || "")
      );
    } else {
      values.sort((a, b) => (b.addedAt || "").localeCompare(a.addedAt || ""));
    }
    return compact ? values.slice(0, 5) : values;
  }, [meetings, query, filter, sort, compact]);

  return (
    <section className="meeting-list-section">
      <div className="section-heading">
        <div>
          <span className="eyebrow">A place for every conversation</span>
          <h2>
            {compact ? "Recent meetings" : "Your meetings"}
            <span className="count-tag">{meetings.length}</span>
          </h2>
        </div>
        {compact ? (
          <Link className="text-button" to="/meetings">
            View all meetings <ArrowUpRight size={14} aria-hidden="true" />
          </Link>
        ) : (
          <Button variant="secondary" disabled={loading} onClick={refresh}>
            Refresh list
          </Button>
        )}
      </div>
      {!compact && (
        <div className="list-toolbar">
          <SearchInput
            label="Search meetings"
            placeholder="Search title, platform, project or bot ID…"
            value={query}
            onChange={e => setQuery(e.target.value)}
          />
          <select
            aria-label="Filter meetings"
            value={filter}
            onChange={e => setFilter(e.target.value)}
          >
            <option value="">All meetings</option>
            <option value="indexed">Indexed knowledge</option>
            <option value="report">Known report available</option>
          </select>
          <select
            aria-label="Sort meetings"
            value={sort}
            onChange={e => setSort(e.target.value)}
          >
            <option value="recent">Recently added</option>
            <option value="date">Meeting date</option>
            <option value="title">Title A–Z</option>
          </select>
        </div>
      )}
      {loading && !meetings.length ? (
        <Skeleton rows={4} />
      ) : visible.length ? (
        <div className="meeting-table">
          <div className="meeting-table-head">
            <span>MEETING</span>
            <span>MEETING DATE</span>
            <span>KNOWLEDGE</span>
            <span />
          </div>
          {visible.map(meeting => (
            <Link
              className="meeting-row"
              key={meeting.botId}
              to={`/meetings/${meeting.botId}`}
            >
              <div className="meeting-row-title">
                <span
                  className={`platform-icon ${
                    meeting.platform === "Google Meet"
                      ? "sage"
                      : meeting.platform === "Zoom"
                        ? "lilac"
                        : "peach"
                  }`}
                >
                  <Video size={19} strokeWidth={1.7} aria-hidden="true" />
                </span>
                <div>
                  <h3>{meeting.title || "Untitled meeting"}</h3>
                  <p>
                    {meeting.platform || "Platform unavailable"}
                    {meeting.language ? ` · ${meeting.language}` : ""}
                  </p>
                </div>
              </div>
              <div className="meeting-row-date">
                <CalendarDays size={13} aria-hidden="true" />
                <span>
                  {formatDate(meeting.meetingDate)}
                  {meeting.duration != null
                    ? ` · ${duration(meeting.duration)}`
                    : ""}
                </span>
              </div>
              <div className="meeting-row-status">
                <StatusBadge
                  value={
                    meeting.reportAvailable
                      ? "completed"
                      : meeting.indexed
                        ? "indexed"
                        : meeting.botStatus || "unknown"
                  }
                >
                  {meeting.reportAvailable
                    ? "Report ready"
                    : meeting.indexed
                      ? "Indexed"
                      : meeting.botStatus
                        ? meeting.botStatus.replaceAll("_", " ")
                        : "Open to review"}
                </StatusBadge>
              </div>
              <ArrowUpRight size={17} className="row-arrow" aria-hidden="true" />
            </Link>
          ))}
        </div>
      ) : (
        <Empty
          icon={<Video size={25} />}
          title={
            meetings.length
              ? "No matching meetings"
              : "Your next meeting starts here."
          }
          description={
            meetings.length
              ? "Try another search or filter."
              : "Add a meeting link, or open an existing bot ID. Your conversations will find a home here."
          }
          action={
            !meetings.length && (
              <Link to="/meetings/new" className="btn btn-primary">
                <Plus size={16} aria-hidden="true" />
                Add your first meeting
              </Link>
            )
          }
        />
      )}
      {error && <ErrorState compact error={error} retry={refresh} />}
      <p className="list-footnote">
        <FileText size={13} aria-hidden="true" />
        Showing indexed meetings and meetings saved in this browser. Missing
        metadata stays unspecified.
      </p>
    </section>
  );
}
