import { useId, useState } from "react";
import type { ReactNode } from "react";
import {
  ArrowUpRight,
  CheckCheck,
  CheckSquare2,
  FileCheck2,
  Files,
  Flag,
  MessageSquareText,
  Quote,
  ShieldAlert,
  Sparkles,
} from "lucide-react";
import { humanize, timecode } from "../../lib/format";
import type {
  Evidence,
  IntelligenceReport,
  Supported,
} from "../../types/intelligence";
import { EvidenceButton, EvidenceViewer } from "../evidence/EvidenceViewer";
import type { EvidenceSelection } from "../evidence/EvidenceViewer";
import { Empty, MoreMenu, StatusBadge } from "../ui/Primitives";
import { TranscriptViewer } from "./TranscriptViewer";

export type ReportTab =
  | "overview"
  | "transcript"
  | "actions"
  | "ask"
  | "requirements"
  | "decisions"
  | "risks"
  | "commitments"
  | "questions"
  | "ambiguities"
  | "follow-ups";

export const reportTabs: Record<ReportTab, string> = {
  overview: "Overview",
  transcript: "Transcript",
  actions: "Action Items",
  ask: "Ask AI",
  requirements: "Requirements",
  decisions: "Decisions",
  risks: "Risks & Blockers",
  commitments: "Commitments",
  questions: "Unanswered Questions",
  ambiguities: "Ambiguities",
  "follow-ups": "Follow-up Recommendations",
};

const primary: ReportTab[] = ["overview", "transcript", "actions", "ask"];
const secondary: ReportTab[] = [
  "requirements",
  "decisions",
  "risks",
  "commitments",
  "questions",
  "ambiguities",
  "follow-ups",
];

function TextList({
  values,
  empty = "Not recorded in this meeting.",
}: {
  values: string[];
  empty?: string;
}) {
  return values.length ? (
    <ul className="editorial-list">
      {values.map((value, i) => (
        <li key={i}>{value}</li>
      ))}
    </ul>
  ) : (
    <p className="muted">{empty}</p>
  );
}

function Verification({ item }: { item: Supported }) {
  return (
    <span className={`verification verification-${item.verification_status}`}>
      <CheckCheck size={13} aria-hidden="true" />
      {item.verification_status === "evidence_matched"
        ? "Evidence matched"
        : "Unverified"}
    </span>
  );
}

function DetailField({
  label,
  children,
}: {
  label: string;
  children: ReactNode;
}) {
  return (
    <div className="detail-field">
      <dt>{label}</dt>
      <dd>{children || "Not stated"}</dd>
    </div>
  );
}

function SectionIntro({
  eyebrow,
  title,
  description,
  count,
}: {
  eyebrow: string;
  title: string;
  description?: string;
  count?: number;
}) {
  return (
    <div className="section-heading">
      <div>
        <span className="eyebrow">{eyebrow}</span>
        <h2>
          {title}
          {count !== undefined && <span className="count-tag">{count}</span>}
        </h2>
        {description && <p className="muted">{description}</p>}
      </div>
    </div>
  );
}

export function ReportViewer({
  report,
  initialTab = "overview",
  selectedSegment,
  onTabChange,
  ask,
}: {
  report: IntelligenceReport;
  initialTab?: ReportTab;
  selectedSegment?: string | null;
  onTabChange?: (tab: ReportTab, segment?: string) => void;
  ask?: ReactNode;
}) {
  const [internalTab, setInternalTab] = useState<ReportTab>(initialTab);
  const [internalSelected, setInternalSelected] = useState(
    selectedSegment ?? null
  );
  const [selection, setSelection] = useState<EvidenceSelection | null>(null);
  const panelId = useId();

  const tab = onTabChange ? initialTab : internalTab;
  const selected =
    onTabChange && selectedSegment !== undefined
      ? selectedSegment
      : internalSelected;

  function choose(next: ReportTab, segment?: string) {
    setInternalTab(next);
    if (segment) setInternalSelected(segment);
    onTabChange?.(next, segment);
  }

  function selectSegment(segment: string) {
    setInternalSelected(segment);
    if (onTabChange) {
      onTabChange(tab, segment);
    }
  }

  function evidence(item: Supported, title: string, relatedItem?: string) {
    setSelection({
      title,
      evidence: item.evidence,
      verification: item.verification_status,
      meetingTitle: report.minutes.title,
      relatedItem,
      botId: report.bot_id,
      onJump: segment => {
        setSelection(null);
        choose("transcript", segment);
      },
    });
  }

  const sourceButton = (item: Supported, title: string, id?: string) => (
    <EvidenceButton
      evidence={item.evidence}
      onClick={() => evidence(item, title, id)}
    />
  );

  const confirmed = report.decisions.filter(
    d => d.confirmation_status === "confirmed"
  );
  const proposals = [
    ...report.decisions.filter(d => d.confirmation_status !== "confirmed"),
    ...report.decision_proposals,
  ];

  return (
    <div className={`report-workspace ${selection ? "has-evidence" : ""}`}>
      <div className="report-main">
        <nav className="report-nav" aria-label="Report sections">
          <div
            className="report-tabs"
            role="tablist"
            aria-label="Primary report sections"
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
              choose(primary[next]);
            }}
          >
            {primary.map((key, i) => (
              <button
                type="button"
                key={key}
                id={`tab-${key}`}
                role="tab"
                aria-selected={tab === key}
                aria-controls={panelId}
                tabIndex={
                  tab === key || (!primary.includes(tab) && i === 0) ? 0 : -1
                }
                onClick={() => choose(key)}
              >
                {reportTabs[key]}
                {key === "ask" && <Sparkles size={13} aria-hidden="true" />}
              </button>
            ))}
          </div>
          <MoreMenu
            label={
              secondary.includes(tab) ? reportTabs[tab] : "More insights"
            }
          >
            {secondary.map(key => (
              <button
                type="button"
                role="menuitem"
                key={key}
                className={key === tab ? "menu-active" : ""}
                aria-current={key === tab ? "true" : undefined}
                onClick={() => choose(key)}
              >
                {reportTabs[key]}
              </button>
            ))}
          </MoreMenu>
        </nav>
        <div
          id={panelId}
          role="tabpanel"
          aria-label={reportTabs[tab]}
          tabIndex={0}
          className="report-panel"
        >
          {tab === "overview" && (
            <>
              <div className="report-intro">
                <span className="eyebrow">
                  <Sparkles size={13} aria-hidden="true" />
                  The meeting, made clear
                </span>
                <h2>
                  {report.summary.objective || "Your meeting at a glance."}
                </h2>
                {report.summary.overall_status && (
                  <p className="report-deck">{report.summary.overall_status}</p>
                )}
                <div className="report-byline">
                  <Verification item={report.summary} />
                  {sourceButton(report.summary, "Executive summary")}
                </div>
              </div>
              <div className="report-highlights">
                {[
                  {
                    name: "Requirements",
                    value: report.requirements.length,
                    key: "requirements" as const,
                    icon: Files,
                  },
                  {
                    name: "Action items",
                    value: report.action_items.length,
                    key: "actions" as const,
                    icon: CheckSquare2,
                  },
                  {
                    name: "Decisions",
                    value: confirmed.length,
                    key: "decisions" as const,
                    icon: FileCheck2,
                  },
                  {
                    name: "Risks",
                    value: report.risks.length,
                    key: "risks" as const,
                    icon: ShieldAlert,
                  },
                ].map(({ name, value, key, icon: Icon }) => (
                  <button
                    type="button"
                    key={key}
                    onClick={() => choose(key)}
                  >
                    <span className={`highlight-icon highlight-${key}`}>
                      <Icon size={19} strokeWidth={1.6} aria-hidden="true" />
                    </span>
                    <span>
                      <strong>{value}</strong>
                      <small>{name}</small>
                    </span>
                    <ArrowUpRight size={16} aria-hidden="true" />
                  </button>
                ))}
              </div>
              <div className="report-columns">
                <section>
                  <h3>Main discussion points</h3>
                  <TextList values={report.summary.main_discussion_points} />
                </section>
                <section>
                  <h3>Important outcomes</h3>
                  <TextList values={report.summary.important_outcomes} />
                </section>
              </div>
              <section className="minutes-section">
                <SectionIntro
                  eyebrow="Minutes of meeting"
                  title="A record you can return to."
                />
                {report.minutes.participants.length > 0 && (
                  <p className="small muted">
                    Participants recorded:{" "}
                    {report.minutes.participants.join(", ")}
                  </p>
                )}
                <div className="report-columns">
                  <section>
                    <h3>Agenda</h3>
                    <TextList values={report.minutes.agenda} />
                  </section>
                  <section>
                    <h3>Discussion topics</h3>
                    <TextList values={report.minutes.discussion_topics} />
                  </section>
                </div>
                <div className="next-steps">
                  <Flag size={20} aria-hidden="true" />
                  <div>
                    <h3>What happens next</h3>
                    <TextList values={report.minutes.next_steps} />
                  </div>
                </div>
                <div className="report-byline">
                  <Verification item={report.minutes} />
                  {sourceButton(report.minutes, "Minutes of meeting")}
                </div>
              </section>
              {report.conflicts.length > 0 && (
                <section className="report-callout">
                  <h3>Conflicting statements need a closer look</h3>
                  {report.conflicts.map((item, i) => (
                    <div key={i}>
                      <p>{item.description}</p>
                      {sourceButton(item, "Potential conflict")}
                    </div>
                  ))}
                </section>
              )}
            </>
          )}
          {tab === "transcript" && (
            <TranscriptViewer
              segments={report.transcript.segments}
              selectedId={selected}
              onSelect={selectSegment}
            />
          )}
          {tab === "actions" && (
            <>
              <SectionIntro
                eyebrow="From discussion to delivery"
                title="Action items"
                count={report.action_items.length}
                description="Assignments as stated in the meeting. Missing owners and dates stay visible."
              />
              {report.action_items.length ? (
                <div className="table-wrap">
                  <table className="action-table">
                    <caption className="sr-only">
                      Action items extracted from this meeting
                    </caption>
                    <thead>
                      <tr>
                        <th scope="col">Task</th>
                        <th scope="col">Owner</th>
                        <th scope="col">Due date</th>
                        <th scope="col">Status</th>
                      </tr>
                    </thead>
                    <tbody>
                      {report.action_items.map(item => (
                        <tr key={item.action_id}>
                          <td>
                            <span className="reference-id">
                              {item.action_id}
                            </span>
                            <h3>{item.title}</h3>
                            <p>{item.description}</p>
                            {item.dependencies.length > 0 && (
                              <p className="small">
                                Depends on: {item.dependencies.join(", ")}
                              </p>
                            )}
                            <div className="report-byline">
                              <Verification item={item} />
                              {sourceButton(item, item.title, item.action_id)}
                            </div>
                          </td>
                          <td data-label="Owner">
                            <span className="owner-label">
                              {item.assigned_to || "Unassigned"}
                            </span>
                          </td>
                          <td data-label="Due date">
                            {item.deadline || "No due date"}
                            {item.priority && (
                              <span className="small muted block">
                                {humanize(item.priority)} priority
                              </span>
                            )}
                          </td>
                          <td data-label="Status">
                            <StatusBadge value={item.status} />
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <Empty
                  title="No action items recorded"
                  description="No supported action items were extracted from this meeting."
                  icon={<CheckSquare2 size={24} />}
                />
              )}
            </>
          )}
          {tab === "requirements" && (
            <>
              <SectionIntro
                eyebrow="The scope, in focus"
                title="Requirements"
                count={report.requirements.length}
                description="Confirmed scope is kept separate from suggestions and unresolved proposals."
              />
              {report.requirements.length ? (
                report.requirements.map(item => (
                  <details
                    className="requirement-row"
                    key={item.requirement_id}
                    open
                  >
                    <summary>
                      <span className="requirement-icon" aria-hidden="true">
                        <Files size={19} />
                      </span>
                      <span>
                        <small className="reference-id">
                          {item.requirement_id}
                        </small>
                        <strong>{item.title}</strong>
                      </span>
                      <StatusBadge value={item.confirmation_status} />
                    </summary>
                    <div className="requirement-body">
                      <p>{item.description}</p>
                      <dl className="detail-grid">
                        <DetailField label="Type">
                          {humanize(item.requirement_type)}
                        </DetailField>
                        <DetailField label="Requested by">
                          {item.requested_by}
                        </DetailField>
                        <DetailField label="Priority">
                          {item.priority
                            ? humanize(item.priority)
                            : "Not stated"}
                        </DetailField>
                        <DetailField label="Time">
                          {timecode(item.start_time)}
                        </DetailField>
                      </dl>
                      {item.acceptance_criteria.length > 0 && (
                        <div>
                          <h4>Acceptance criteria</h4>
                          <TextList values={item.acceptance_criteria} />
                        </div>
                      )}
                      {item.dependencies.length > 0 && (
                        <div>
                          <h4>Dependencies</h4>
                          <TextList values={item.dependencies} />
                        </div>
                      )}
                      <div className="report-byline">
                        <Verification item={item} />
                        {sourceButton(item, item.title, item.requirement_id)}
                      </div>
                    </div>
                  </details>
                ))
              ) : (
                <Empty
                  title="No requirements recorded"
                  description="Confirmed and proposed requirements will appear here when present in the report."
                  icon={<Files size={24} />}
                />
              )}
            </>
          )}
          {tab === "decisions" && (
            <>
              <SectionIntro
                eyebrow="Agreements, without assumptions"
                title="Decisions"
                count={confirmed.length}
              />
              <h3 className="subsection-heading">Confirmed decisions</h3>
              {confirmed.length ? (
                confirmed.map(item => (
                  <article className="insight-row" key={item.decision_id}>
                    <div className="insight-icon sage" aria-hidden="true">
                      <FileCheck2 size={20} />
                    </div>
                    <div>
                      <span className="reference-id">{item.decision_id}</span>
                      <h3>{item.description}</h3>
                      <dl className="detail-grid">
                        <DetailField label="Decision maker">
                          {item.decision_maker}
                        </DetailField>
                        <DetailField label="Timestamp">
                          {timecode(item.timestamp)}
                        </DetailField>
                      </dl>
                      {item.reason && (
                        <p>
                          <strong>Reason: </strong>
                          {item.reason}
                        </p>
                      )}
                      {item.impact && (
                        <p>
                          <strong>Impact: </strong>
                          {item.impact}
                        </p>
                      )}
                      <div className="report-byline">
                        <Verification item={item} />
                        {sourceButton(
                          item,
                          "Confirmed decision",
                          item.decision_id
                        )}
                      </div>
                    </div>
                  </article>
                ))
              ) : (
                <p className="muted">No confirmed decisions in this report.</p>
              )}
              <h3 className="subsection-heading">
                Proposals &amp; pending decisions{" "}
                <span className="count-tag">{proposals.length}</span>
              </h3>
              {proposals.length ? (
                proposals.map((item, i) => (
                  <article
                    className="insight-row"
                    key={`${item.decision_id}-${i}`}
                  >
                    <div className="insight-icon lilac" aria-hidden="true">
                      <MessageSquareText size={20} />
                    </div>
                    <div>
                      <StatusBadge value={item.confirmation_status} />
                      <h3>{item.description}</h3>
                      {item.reason && <p>{item.reason}</p>}
                      {item.impact && <p>{item.impact}</p>}
                      <p className="small muted">
                        {item.decision_maker || "Decision maker not stated"} ·{" "}
                        {timecode(item.timestamp)}
                      </p>
                      <div className="report-byline">
                        <Verification item={item} />
                        {sourceButton(
                          item,
                          "Proposed decision",
                          item.decision_id
                        )}
                      </div>
                    </div>
                  </article>
                ))
              ) : (
                <p className="muted">No proposals recorded.</p>
              )}
            </>
          )}
          {tab === "risks" && (
            <>
              <SectionIntro
                eyebrow="Keep the important things in view"
                title="Risks & blockers"
                count={report.risks.length}
              />
              {report.risks.length ? (
                report.risks.map(item => (
                  <article className="risk-row" key={item.risk_id}>
                    <div className="risk-top">
                      <span className="reference-id">{item.risk_id}</span>
                      <span
                        className={`severity severity-${
                          item.severity || "unknown"
                        }`}
                      >
                        <ShieldAlert size={14} aria-hidden="true" />
                        {item.severity
                          ? `${humanize(item.severity)} severity`
                          : "Severity not stated"}
                      </span>
                    </div>
                    <span className="eyebrow">{humanize(item.category)}</span>
                    <h3>{item.description}</h3>
                    {item.suggested_mitigation && (
                      <div className="suggestion">
                        <span>
                          <Sparkles size={14} aria-hidden="true" />
                          {item.mitigation_source === "ai_generated"
                            ? "AI-generated mitigation suggestion"
                            : "Mitigation discussed in meeting"}
                        </span>
                        <p>{item.suggested_mitigation}</p>
                      </div>
                    )}
                    <div className="report-byline">
                      <Verification item={item} />
                      {sourceButton(item, "Risk or blocker", item.risk_id)}
                    </div>
                  </article>
                ))
              ) : (
                <Empty
                  title="No risks recorded"
                  description="No supported risks or blockers were extracted."
                  icon={<ShieldAlert size={24} />}
                />
              )}
            </>
          )}
          {tab === "commitments" && (
            <>
              <SectionIntro
                eyebrow="Promises made explicit"
                title="Commitments"
                count={report.commitments.length}
              />
              {report.commitments.map(item => (
                <article className="insight-row" key={item.commitment_id}>
                  <div className="insight-icon lilac" aria-hidden="true">
                    <CheckCheck size={20} />
                  </div>
                  <div>
                    <span className="reference-id">{item.commitment_id}</span>
                    <h3>{item.commitment}</h3>
                    <p>
                      {item.person || "Person not stated"} ·{" "}
                      {item.expected_completion_date ||
                        "Completion date not stated"}{" "}
                      · {timecode(item.timestamp)}
                    </p>
                    {[...item.related_action_ids, ...item.related_requirement_ids]
                      .length > 0 && (
                      <p className="small muted">
                        Related:{" "}
                        {[
                          ...item.related_action_ids,
                          ...item.related_requirement_ids,
                        ].join(", ")}
                      </p>
                    )}
                    <div className="report-byline">
                      <Verification item={item} />
                      {sourceButton(
                        item,
                        "Explicit commitment",
                        item.commitment_id
                      )}
                    </div>
                  </div>
                </article>
              ))}
              {!report.commitments.length && (
                <Empty
                  title="No explicit commitments"
                  description="Only commitments supported by the meeting transcript are listed."
                />
              )}
            </>
          )}
          {tab === "questions" && (
            <>
              <SectionIntro
                eyebrow="Close the loop"
                title="Unanswered questions"
                count={report.unanswered_questions.length}
              />
              {report.unanswered_questions.map(item => (
                <article className="insight-row" key={item.question_id}>
                  <div className="insight-icon peach" aria-hidden="true">
                    <MessageSquareText size={20} />
                  </div>
                  <div>
                    <span className="reference-id">{item.question_id}</span>
                    <h3>{item.question}</h3>
                    <p className="muted small">
                      Raised by {item.raised_by || "an unidentified speaker"}
                      {item.related_topic ? ` · ${item.related_topic}` : ""}
                    </p>
                    {item.suggested_follow_up && (
                      <div className="suggestion">
                        <span>
                          <Sparkles size={13} aria-hidden="true" />
                          AI-generated follow-up suggestion
                        </span>
                        <p>{item.suggested_follow_up}</p>
                      </div>
                    )}
                    <div className="report-byline">
                      <Verification item={item} />
                      {sourceButton(
                        item,
                        "Unanswered question",
                        item.question_id
                      )}
                    </div>
                  </div>
                </article>
              ))}
              {!report.unanswered_questions.length && (
                <Empty
                  title="No open questions recorded"
                  description="Questions still awaiting an answer will appear here."
                />
              )}
            </>
          )}
          {tab === "ambiguities" && (
            <>
              <SectionIntro
                eyebrow="Make room for clarity"
                title="Requirement ambiguities"
                count={report.ambiguities.length}
              />
              {report.ambiguities.map(item => (
                <article className="insight-row" key={item.ambiguity_id}>
                  <div className="insight-icon peach" aria-hidden="true">
                    <Quote size={20} />
                  </div>
                  <div>
                    <span className="reference-id">{item.ambiguity_id}</span>
                    <h3>{item.description}</h3>
                    {item.related_requirement_ids.length > 0 && (
                      <p className="small muted">
                        Related: {item.related_requirement_ids.join(", ")}
                      </p>
                    )}
                    <div className="suggestion">
                      <span>
                        <Sparkles size={13} aria-hidden="true" />
                        AI-generated clarification question
                      </span>
                      <p>{item.clarification_question}</p>
                    </div>
                    <div className="report-byline">
                      <Verification item={item} />
                      {sourceButton(
                        item,
                        "Requirement ambiguity",
                        item.ambiguity_id
                      )}
                    </div>
                  </div>
                </article>
              ))}
              {!report.ambiguities.length && (
                <Empty
                  title="No ambiguities recorded"
                  description="Incomplete requirements and suggested clarifications will appear here."
                />
              )}
            </>
          )}
          {tab === "follow-ups" && (
            <>
              <SectionIntro
                eyebrow="A thoughtful next step"
                title="Follow-up recommendations"
                count={report.follow_up_recommendations.length}
                description="These are AI-generated suggestions, not decisions made by participants."
              />
              {report.follow_up_recommendations.map(item => (
                <article className="insight-row" key={item.recommendation_id}>
                  <div className="insight-icon sage" aria-hidden="true">
                    <Sparkles size={20} />
                  </div>
                  <div>
                    <span className="eyebrow">AI-generated suggestion</span>
                    <h3>{item.recommendation}</h3>
                    <p className="small muted">
                      {item.related_item_ids.length
                        ? `Related: ${item.related_item_ids.join(", ")}`
                        : "No related item references"}
                    </p>
                    <span className="reference-id">
                      {item.recommendation_id}
                    </span>
                  </div>
                </article>
              ))}
              {!report.follow_up_recommendations.length && (
                <Empty
                  title="No follow-up recommendations"
                  description="There are no stored suggestions for this meeting."
                />
              )}
            </>
          )}
          {tab === "ask" &&
            (ask || (
              <Empty
                title="Ask about this meeting"
                description="Open the workspace assistant to ask a question using indexed meeting evidence."
              />
            ))}
        </div>
      </div>
      <EvidenceViewer selection={selection} onClose={() => setSelection(null)} />
    </div>
  );
}

export function evidenceFromSegments(
  segments: {
    segment_id: string;
    text: string;
    speaker: string | null;
    start_time: number | null;
    end_time: number | null;
  }[]
): Evidence[] {
  return segments.map(({ text, ...segment }) => ({ ...segment, quote: text }));
}
