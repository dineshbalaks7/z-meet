import { useId, useState } from "react";
import {
  ArrowUpRight,
  Check,
  CheckSquare2,
  ChevronRight,
  FileText,
  MessageSquareText,
  Sparkles,
} from "lucide-react";
import { Link } from "react-router-dom";
import { sampleAnswer, sampleReport } from "../../demo/sample";
import { timecode } from "../../lib/format";
import { EvidenceViewer } from "../evidence/EvidenceViewer";
import type { EvidenceSelection } from "../evidence/EvidenceViewer";
import { Mark } from "../brand/Logo";

const previewTabs = ["Overview", "Transcript", "Action Items", "Ask AI"] as const;

export function SampleChat({ compact = false }: { compact?: boolean }) {
  const [shown, setShown] = useState(true);
  const [selection, setSelection] = useState<EvidenceSelection | null>(null);

  return (
    <div className={`sample-chat ${compact ? "compact" : ""}`}>
      <p className="eyebrow">
        <Sparkles size={13} aria-hidden="true" />
        Local sample · no AI request
      </p>
      <button
        type="button"
        className="sample-question"
        onClick={() => setShown(value => !value)}
        aria-expanded={shown}
      >
        What did we decide about Excel export?
        <ChevronRight size={17} aria-hidden="true" />
      </button>
      {shown && (
        <div className="sample-answer">
          <div className="assistant-mark">
            <Mark />
            <strong>Z-Meet</strong>
            <span>Example answer</span>
          </div>
          <p>{sampleAnswer.answer}</p>
          <div className="citation-chips">
            {sampleAnswer.citations.map((c, i) => (
              <button
                type="button"
                key={c.chunk_id}
                onClick={() =>
                  setSelection({
                    title: `Sample source ${i + 1}`,
                    meetingTitle: c.meeting_title,
                    evidence: [
                      {
                        segment_id: c.segment_ids[0],
                        quote: c.evidence,
                        speaker: c.speaker,
                        start_time: c.start_time,
                        end_time: c.end_time,
                      },
                    ],
                    verification: "citation_matched",
                    botId: undefined,
                  })
                }
              >
                <FileText size={13} aria-hidden="true" />
                Source {i + 1}
                <span>{timecode(c.start_time)}</span>
                <ArrowUpRight size={12} aria-hidden="true" />
              </button>
            ))}
          </div>
        </div>
      )}
      <EvidenceViewer selection={selection} onClose={() => setSelection(null)} />
    </div>
  );
}

export function ProductPreview() {
  const [tab, setTab] = useState<(typeof previewTabs)[number]>("Overview");
  const panelId = useId();

  return (
    <div className="product-preview" id="sample-report">
      <div className="preview-topbar">
        <div className="preview-dots" aria-hidden="true">
          <i />
          <i />
          <i />
        </div>
        <span>
          <Mark />A little clarity goes a long way.
        </span>
        <span className="sample-label">Fictional sample data</span>
      </div>
      <div className="preview-body">
        <aside className="preview-sidebar" aria-hidden="true">
          <Mark />
          <div>
            <FileText size={17} />
          </div>
          <div className="active">
            <CheckSquare2 size={17} />
          </div>
          <div>
            <MessageSquareText size={17} />
          </div>
        </aside>
        <div className="preview-workspace">
          <div className="preview-heading">
            <div>
              <span className="eyebrow">
                MEETING BRIEF <span>DEC 12, 2026 · 26 MIN</span>
              </span>
              <h3>
                Product Planning &amp;
                <br className="preview-title-break" /> Delivery Discussion
              </h3>
            </div>
            <span className="preview-ready">
              <Check size={12} aria-hidden="true" />
              Ready to review
            </span>
          </div>
          <div
            className="preview-tabs"
            role="tablist"
            aria-label="Sample product preview"
            onKeyDown={event => {
              if (
                !["ArrowLeft", "ArrowRight", "Home", "End"].includes(event.key)
              ) {
                return;
              }
              const buttons = [
                ...event.currentTarget.querySelectorAll<HTMLButtonElement>(
                  '[role="tab"]'
                ),
              ];
              const index = buttons.indexOf(
                document.activeElement as HTMLButtonElement
              );
              if (index === -1) return;
              const next =
                event.key === "Home"
                  ? 0
                  : event.key === "End"
                    ? buttons.length - 1
                    : (index +
                        (event.key === "ArrowRight" ? 1 : -1) +
                        buttons.length) %
                      buttons.length;
              event.preventDefault();
              buttons[next].focus();
              setTab(previewTabs[next]);
            }}
          >
            {previewTabs.map(t => (
              <button
                type="button"
                key={t}
                role="tab"
                aria-selected={tab === t}
                aria-controls={panelId}
                tabIndex={tab === t ? 0 : -1}
                onClick={() => setTab(t)}
              >
                {t}
                {t === "Ask AI" && <Sparkles size={11} aria-hidden="true" />}
              </button>
            ))}
          </div>
          <div
            className="preview-panel"
            id={panelId}
            role="tabpanel"
            aria-label={`Sample ${tab}`}
            key={tab}
          >
            {tab === "Overview" && (
              <>
                <div className="preview-overview">
                  <div>
                    <span className="eyebrow">
                      <Sparkles size={12} aria-hidden="true" />
                      EXECUTIVE SUMMARY
                    </span>
                    <h4>
                      A shared scope.
                      <br />A clear next step.
                    </h4>
                    <p>
                      The team aligned on Excel export for the first release. The
                      API is committed for Friday, with staging access still to
                      be resolved.
                    </p>
                  </div>
                  <div className="preview-highlights">
                    {[
                      ["2", "Requirements", "lilac"],
                      ["1", "Action item", "peach"],
                      ["1", "Decision", "sage"],
                    ].map(([count, label, color]) => (
                      <div key={label} className={color}>
                        <strong>{count}</strong>
                        <span>{label}</span>
                      </div>
                    ))}
                  </div>
                </div>
                <div className="preview-decision">
                  <span className="check-disc" aria-hidden="true">
                    <Check size={15} />
                  </span>
                  <div>
                    <span className="eyebrow">CONFIRMED DECISION</span>
                    <p>Excel export is in the first release.</p>
                  </div>
                  <span className="preview-evidence">
                    <FileText size={12} aria-hidden="true" />
                    01:21
                  </span>
                </div>
              </>
            )}
            {tab === "Transcript" && (
              <div className="preview-transcript">
                {sampleReport.transcript.segments.slice(1, 4).map((s, i) => (
                  <div key={s.segment_id}>
                    <span className={`small-avatar avatar-${i}`} aria-hidden="true">
                      {s.speaker?.slice(-1)}
                    </span>
                    <div>
                      <strong>
                        {s.speaker}
                        <span>{timecode(s.start_time)}</span>
                      </strong>
                      <p>{s.text}</p>
                    </div>
                  </div>
                ))}
              </div>
            )}
            {tab === "Action Items" && (
              <div className="preview-action">
                <span className="eyebrow">ACT-001 · OPEN</span>
                <h4>Complete the export API</h4>
                <p>{sampleReport.action_items[0].description}</p>
                <div>
                  <span>
                    <span className="small-avatar" aria-hidden="true">
                      3
                    </span>
                    Speaker 3
                  </span>
                  <span>Due Friday</span>
                  <span className="sample-tag">Staging access required</span>
                </div>
                <blockquote>
                  “I’ll complete the export API by Friday.”
                  <span>Speaker 3 · 02:05</span>
                </blockquote>
              </div>
            )}
            {tab === "Ask AI" && <SampleChat compact />}
          </div>
          <Link className="preview-full-link" to="/sample">
            Explore the full sample report{" "}
            <ArrowUpRight size={14} aria-hidden="true" />
          </Link>
        </div>
      </div>
    </div>
  );
}
