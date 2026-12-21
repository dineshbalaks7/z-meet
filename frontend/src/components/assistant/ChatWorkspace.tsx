import { useEffect, useId, useRef, useState } from "react";
import {
  ArrowUp,
  ArrowUpRight,
  CheckSquare2,
  FileCheck2,
  FileText,
  Copy,
  CornerDownLeft,
  Library,
  Plus,
  ShieldAlert,
  Sparkles,
  ShieldCheck,
} from "lucide-react";
import { Link } from "react-router-dom";
import { Mark } from "../brand/Logo";
import { EvidenceViewer } from "../evidence/EvidenceViewer";
import type { EvidenceSelection } from "../evidence/EvidenceViewer";
import { ErrorState, Loading, useToast } from "../ui/Primitives";
import { ScopeFilters } from "./ScopeFilters";
import { askMeeting } from "../../services/zmeet";
import { useWorkspace } from "../../providers/WorkspaceProvider";
import { timecode } from "../../lib/format";
import { getApiErrorMessage } from "../../lib/api";
import type { RagAnswer, RagFilters } from "../../types/intelligence";

const prompts = [
  { label: "Explore the scope", text: "What requirements were discussed?", icon: FileText },
  { label: "Find the decisions", text: "What decisions were made?", icon: FileCheck2 },
  { label: "Know what’s next", text: "What are the pending action items?", icon: CheckSquare2 },
  { label: "See the bigger picture", text: "What risks were identified?", icon: ShieldAlert },
];

interface Message {
  id: string;
  question: string;
  answer?: RagAnswer;
  pending?: boolean;
  interrupted?: boolean;
  failureMessage?: string;
}

export function ChatWorkspace({
  botId,
  embedded = false,
}: {
  botId?: string;
  embedded?: boolean;
}) {
  const storageKey = `z-meet-chat-v1:${botId || "workspace"}`;
  const [messages, setMessages] = useState<Message[]>(() => {
    try {
      const saved: Message[] = JSON.parse(
        sessionStorage.getItem(storageKey) || "[]"
      );
      return Array.isArray(saved)
        ? saved
            .slice(-30)
            .map(m => ({ ...m, pending: false, interrupted: !!m.pending || m.interrupted }))
        : [];
    } catch {
      return [];
    }
  });
  const [question, setQuestion] = useState("");
  const [filters, setFilters] = useState<RagFilters>(
    botId ? { bot_ids: [botId] } : {}
  );
  const [language, setLanguage] = useState("en");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [selection, setSelection] = useState<EvidenceSelection | null>(null);

  const locked = useRef(false);
  const alive = useRef(true);
  const composer = useRef<HTMLTextAreaElement>(null);
  const end = useRef<HTMLDivElement>(null);
  const history = useRef(messages);
  const toast = useToast();
  const questionId = useId();
  const { meetings, loading: sourcesLoading, error: sourcesError } = useWorkspace();
  const indexedMeetings = meetings.filter(meeting => meeting.indexed);
  const sourceLabel = botId || filters.bot_ids?.length
    ? "One meeting in focus"
    : sourcesLoading
      ? "Loading your meeting library"
      : sourcesError
        ? "Choose the context for your question"
        : `${indexedMeetings.length} indexed ${indexedMeetings.length === 1 ? "meeting" : "meetings"}`;

  async function copyAnswer(text: string) {
    try {
      await navigator.clipboard.writeText(text);
      toast("Answer copied");
    } catch {
      toast("Clipboard unavailable. Select the answer text to copy it.");
    }
  }

  useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
    };
  }, []);

  function save(next: Message[]) {
    history.current = next;
    try {
      sessionStorage.setItem(storageKey, JSON.stringify(next.slice(-30)));
    } catch {
      /* Chat still works without browser persistence. */
    }
    if (alive.current) setMessages(next);
  }

  async function submit(event?: React.FormEvent) {
    event?.preventDefault();
    const text = question.trim();
    if (!text || locked.current) return;
    if (new TextEncoder().encode(text).length > 2000) {
      setError(
        new Error(
          "Keep your question within 2,000 UTF-8 bytes. Shorter multilingual questions work best."
        )
      );
      return;
    }
    if (filters.date_from && filters.date_to && filters.date_from > filters.date_to) {
      setError(new Error("Choose a start date before the end date."));
      return;
    }

    locked.current = true;
    setBusy(true);
    setError(null);
    const id = crypto.randomUUID();
    save([...history.current, { id, question: text, pending: true }]);
    setQuestion("");

    try {
      const result = await askMeeting(
        text,
        botId ? { ...filters, bot_ids: [botId] } : filters,
        language
      );
      save(
        history.current.map(m =>
          m.id === id ? { ...m, pending: false, answer: result } : m
        )
      );
    } catch (reason) {
      save(
        history.current.map(m =>
          m.id === id
            ? { ...m, pending: false, failureMessage: getApiErrorMessage(reason) }
            : m
        )
      );
      if (alive.current) {
        setError(reason);
        setQuestion(text);
      }
    } finally {
      locked.current = false;
      if (alive.current) {
        setBusy(false);
        composer.current?.focus();
        try {
          end.current?.scrollIntoView?.({
            block: "nearest",
            behavior: "instant" as ScrollBehavior,
          });
        } catch {
          /* Safe fallback in test environments. */
        }
      }
    }
  }

  return (
    <div
      className={`chat-layout ask-workspace ${embedded ? "embedded" : ""} ${messages.length ? "has-conversation" : "is-welcome"} ${
        selection ? "has-evidence" : ""
      }`}
    >
      <div className="chat-workspace">
        <div className="chat-topline">
          <div className="chat-topline-inner">
            <div className="ask-heading"><Mark /><div><strong>Ask Z-Meet</strong><span>Your meeting companion</span></div></div>
            {messages.length > 0 ? (
              <button
                type="button"
                className="text-button small"
                disabled={busy}
                onClick={() => {
                  save([]);
                  setSelection(null);
                  setError(null);
                  toast("Conversation cleared from this tab");
                }}
              >
                <Plus size={14} aria-hidden="true" />
                New conversation
              </button>
            ) : <Link className="ask-library-link" to="/meetings">Browse meetings <ArrowUpRight size={14} aria-hidden="true" /></Link>}
          </div>
        </div>
        <div className="ask-source-bar">
          <div className="ask-source-label"><Library size={15} aria-hidden="true"/><span>Your sources<small>{sourceLabel}</small></span></div>
          <ScopeFilters value={filters} onChange={setFilters} lockedBotId={botId} disabled={busy} variant="chat" />
        </div>
        <div className="conversation" aria-label="Meeting conversation">
          {!messages.length ? (
            <div className="chat-welcome">
              <div className="ask-illustration" aria-hidden="true"><svg viewBox="0 0 112 78" fill="none"><rect x="12" y="10" width="66" height="44" rx="15"/><path d="M26 54v12l15-12M34 26h24M34 35h14"/><path className="ask-second-bubble" d="M83 26h3c9 0 15 6 15 15v15c0 8-6 14-14 14h-7l-11 7v-7h-8c-8 0-14-6-14-14"/><path className="ask-wave" d="M65 45v6m6-11v16m6-12v8m6-15v21m6-12v5"/></svg><span className="ask-illustration-spark">✳</span></div>
              <span className="eyebrow">A LITTLE CONTEXT GOES A LONG WAY</span>
              <h1>
                <span>Every meeting.</span>
                <em>A clearer answer.</em>
              </h1>
              <p>Connect the dots across your conversations.<br/>Every answer leads back to the source.</p>
              <div className="ask-starters"><span className="ask-starters-label">A few places to begin</span>
              <div className="suggested-questions">
                {prompts.map(({ label, text, icon: Icon }, i) => (
                  <button
                    type="button"
                    key={text}
                    aria-label={text}
                    onClick={() => {
                      setQuestion(text);
                      composer.current?.focus();
                    }}
                  >
                    <span className={`prompt-icon prompt-${i}`} aria-hidden="true">
                      <Icon size={17} strokeWidth={1.75} />
                    </span>
                    <span className="prompt-text"><strong>{label}</strong><span>{text}</span></span>
                    <ArrowUpRight size={15} aria-hidden="true" />
                  </button>
                ))}
              </div>
              </div>
              {!sourcesLoading && !sourcesError && !indexedMeetings.length && !botId && <p className="ask-empty-library"><Library size={13} aria-hidden="true"/>Your library is ready for its first meeting. <Link to="/meetings">Add meeting knowledge <ArrowUpRight size={12}/></Link></p>}
            </div>
          ) : (
            <div className="message-list">
              {messages.map(message => (
                <article key={message.id} className="conversation-turn">
                  <div className="user-message">
                    <span>You</span>
                    <p>{message.question}</p>
                  </div>
                  {message.pending && (
                    <div className="assistant-message">
                      <Mark />
                      <Loading>Finding the relevant words…</Loading>
                    </div>
                  )}
                  {message.failureMessage && !message.answer && (
                    <p className="message-interrupted" role="status">
                      {message.failureMessage} Your question has not been
                      resubmitted automatically.
                    </p>
                  )}
                  {message.interrupted && !message.failureMessage && !message.answer && (
                    <p className="message-interrupted" role="status">
                      This request didn’t finish in this view. It has not been
                      resubmitted.
                    </p>
                  )}
                  {message.answer && (
                    <div className="assistant-answer">
                      <div className="assistant-mark">
                        <Mark />
                        <strong>Z-Meet</strong>
                        <span>
                          {message.answer.status === "answered"
                            ? "From your meeting records"
                            : "More context needed"}
                        </span>
                        <button type="button" className="ask-copy-answer" aria-label="Copy answer" onClick={() => { void copyAnswer(message.answer!.answer); }}><Copy size={14} aria-hidden="true"/></button>
                      </div>
                      <div className="answer-text">
                        {message.answer.answer
                          .split("\n")
                          .filter(Boolean)
                          .map((paragraph, i) => (
                            <p key={i}>{paragraph}</p>
                          ))}
                      </div>
                      {message.answer.citations.length > 0 && (
                        <div className="answer-sources">
                          <span className="eyebrow">Sources</span>
                          <div className="source-card-list">
                            {message.answer.citations.map((citation, i) => (
                              <button
                                type="button"
                                className="source-card"
                                key={`${citation.chunk_id}-${i}`}
                                title={citation.evidence}
                                onClick={() =>
                                  setSelection({
                                    title: `Source ${i + 1}`,
                                    meetingTitle: citation.meeting_title,
                                    botId: citation.bot_id,
                                    verification:
                                      message.answer?.verification_status,
                                    evidence: citation.segment_ids.map(
                                      segment_id => ({
                                        segment_id,
                                        quote: citation.evidence,
                                        speaker: citation.speaker,
                                        start_time: citation.start_time,
                                        end_time: citation.end_time,
                                      })
                                    ),
                                  })
                                }
                              >
                                <span className="source-number">{i + 1}</span>
                                <span className="source-title">
                                  {citation.meeting_title ||
                                    "Untitled meeting"}
                                </span>
                                <span className="source-meta">
                                  {timecode(citation.start_time)}
                                </span>
                                <ArrowUpRight size={12} aria-hidden="true" />
                              </button>
                            ))}
                          </div>
                        </div>
                      )}
                      {message.answer.warnings.length > 0 && (
                        <details className="answer-notes">
                          <summary>Notes on this answer</summary>
                          {message.answer.warnings.map((warning, i) => (
                            <p key={i}>{warning}</p>
                          ))}
                        </details>
                      )}
                      <p className="answer-footer">
                        <Sparkles size={12} aria-hidden="true" />
                        {message.answer.status === "answered"
                          ? "Source references matched. Review the original words for important decisions."
                          : "Try a narrower question, a different scope, or index the relevant meeting."}
                        {message.answer.metrics.answer_cache_hit === true && (
                          <span>Saved answer</span>
                        )}
                      </p>
                    </div>
                  )}
                </article>
              ))}
              <div ref={end} />
            </div>
          )}
        </div>
        <div className="chat-composer-area">
          <div className="chat-composer-inner">
            {error != null && <ErrorState compact error={error} />}
            <form
              noValidate
              className="chat-composer"
              onSubmit={event => {
                void submit(event);
              }}
            >
              <div className="ask-composer-label"><Sparkles size={13} aria-hidden="true"/><label htmlFor={questionId}>Ask your meeting knowledge</label><span>Original sources. Clearer context.</span></div>
              <label className="sr-only" htmlFor={questionId}>
                Ask a question about your meetings
              </label>
              <textarea
                ref={composer}
                id={questionId}
                placeholder={
                  botId
                    ? "What would you like to know about this meeting?"
                    : "What would you like to know?"
                }
                value={question}
                onChange={event => setQuestion(event.target.value)}
                disabled={busy}
                rows={1}
                onInput={event => { const input = event.currentTarget; input.style.height = "auto"; input.style.height = `${Math.min(input.scrollHeight, 144)}px`; }}
                onKeyDown={event => {
                  if (
                    event.key === "Enter" &&
                    !event.shiftKey &&
                    !event.nativeEvent.isComposing
                  ) {
                    event.preventDefault();
                    void submit();
                  }
                }}
              />
              <div className="composer-bottom">
                <span>
                  <ShieldCheck size={13} aria-hidden="true" />
                  Answers with sources
                </span>
                <label className="answer-language">
                  <span className="sr-only">Answer language</span>
                  <select
                    value={language}
                    onChange={e => setLanguage(e.target.value)}
                    disabled={busy}
                  >
                    <option value="en">English</option>
                    <option value="ta">தமிழ்</option>
                    <option value="hi">हिन्दी</option>
                  </select>
                </label>
                <button
                  className="send-button"
                  type="submit"
                  aria-label="Send question"
                  disabled={busy || !question.trim()}
                >
                  <ArrowUp size={18} aria-hidden="true" />
                </button>
              </div>
            </form>
            <p className="composer-note">
              AI can miss context. Always check the original source.{" "}
              <span><CornerDownLeft size={12} aria-hidden="true"/>Enter to send · Shift+Enter for a new line</span>
            </p>
          </div>
        </div>
      </div>
      <EvidenceViewer selection={selection} onClose={() => setSelection(null)} />
    </div>
  );
}
