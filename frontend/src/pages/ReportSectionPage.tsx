import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { ArrowUpRight, Files } from "lucide-react";
import { ReportViewer, reportTabs } from "../components/reports/ReportViewer";
import type { ReportTab } from "../components/reports/ReportViewer";
import { ChatWorkspace } from "../components/assistant/ChatWorkspace";
import { Empty, ErrorState, Skeleton } from "../components/ui/Primitives";
import { useRead } from "../hooks/useRead";
import { isUuid } from "../lib/format";
import { useWorkspace } from "../providers/WorkspaceProvider";
import { getReport } from "../services/zmeet";

function StoredSection({ id, section }: { id: string; section: ReportTab }) {
  const { data, loading, error, refresh } = useRead(() => getReport(id));

  if (loading) return <Skeleton rows={5} />;
  if (error || !data) {
    return (
      <>
        <ErrorState
          error={error || new Error("No stored report is available.")}
          retry={refresh}
        />
        <Link className="text-button" to={`/meetings/${id}`}>
          Open meeting processing <ArrowUpRight size={14} aria-hidden="true" />
        </Link>
      </>
    );
  }

  return (
    <>
      <div className="section-heading">
        <h2>{data.minutes.title || "Untitled meeting"}</h2>
        <Link className="text-button" to={`/meetings/${id}`}>
          Full meeting <ArrowUpRight size={14} aria-hidden="true" />
        </Link>
      </div>
      <ReportViewer
        key={`${id}-${section}`}
        report={data}
        initialTab={section}
        ask={<ChatWorkspace embedded botId={id} />}
      />
    </>
  );
}

export function ReportSectionPage({ section }: { section: ReportTab }) {
  const { meetings } = useWorkspace();
  const [params, setParams] = useSearchParams();
  const paramMeeting = params.get("meeting");
  const validParam = paramMeeting && isUuid(paramMeeting) ? paramMeeting : "";
  const [localId, setLocalId] = useState("");
  const id = validParam || localId;

  function selectMeeting(nextId: string) {
    setLocalId(nextId);
    const next = new URLSearchParams(params);
    if (nextId) next.set("meeting", nextId);
    else next.delete("meeting");
    setParams(next, { replace: true });
  }

  return (
    <div>
      <header className="page-intro compact">
        <span className="eyebrow">KEEP THE ORIGINAL CONTEXT</span>
        <h1>
          {reportTabs[section]} <em>in context.</em>
        </h1>
        <p>
          Choose one meeting to review its stored intelligence and supporting
          evidence.
        </p>
      </header>
      <label className="field-label" htmlFor="section-meeting">
        Meeting
      </label>
      <select
        id="section-meeting"
        className="input section-meeting-select"
        value={id}
        onChange={e => selectMeeting(e.target.value)}
      >
        <option value="">Choose a meeting…</option>
        {validParam && !meetings.some(m => m.botId === validParam) && (
          <option value={validParam}>
            Meeting {validParam.slice(0, 8)}
          </option>
        )}
        {meetings.map(m => (
          <option key={m.botId} value={m.botId}>
            {m.title || `Meeting ${m.botId.slice(0, 8)}`}
          </option>
        ))}
      </select>
      {id ? (
        <StoredSection key={`${id}-${section}`} id={id} section={section} />
      ) : (
        <Empty
          icon={<Files size={25} />}
          title="A meeting gives the insight its meaning."
          description="Select a meeting above, or open an existing meeting by bot ID."
          action={
            <Link className="btn btn-secondary" to="/meetings">
              Open meetings
            </Link>
          }
        />
      )}
    </div>
  );
}
