import { useRef, useState } from "react";
import { ArrowRight, ArrowUpRight, Quote, Search } from "lucide-react";
import { Link } from "react-router-dom";
import { ScopeFilters } from "../components/assistant/ScopeFilters";
import { EvidenceViewer } from "../components/evidence/EvidenceViewer";
import type { EvidenceSelection } from "../components/evidence/EvidenceViewer";
import { Button } from "../components/ui/Button";
import { Empty, ErrorState, Loading } from "../components/ui/Primitives";
import { formatDate, humanize, timecode } from "../lib/format";
import { searchMeetings } from "../services/zmeet";
import type { RagFilters, SearchResult } from "../types/intelligence";

export function SearchMeetingsPage() {
  const [question, setQuestion] = useState("");
  const [filters, setFilters] = useState<RagFilters>({});
  const [result, setResult] = useState<SearchResult | null>(null);
  const [lastQuery, setLastQuery] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [selection, setSelection] = useState<EvidenceSelection | null>(null);
  const lock = useRef(false);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (lock.current || !question.trim()) return;
    if (new TextEncoder().encode(question).length > 2000) {
      setError(new Error("Keep your search within 2,000 UTF-8 bytes."));
      return;
    }
    if (filters.date_from && filters.date_to && filters.date_from > filters.date_to) {
      setError(new Error("Choose a start date before the end date."));
      return;
    }
    lock.current = true;
    setBusy(true);
    setError(null);
    try {
      const value = await searchMeetings(question.trim(), filters);
      setResult(value);
      setLastQuery(question.trim());
    } catch (reason) {
      setError(reason);
    } finally {
      lock.current = false;
      setBusy(false);
    }
  }

  return (
    <div className={`search-page ${selection ? "has-evidence" : ""}`}>
      <div className="search-main">
        <header className="page-intro compact">
          <span className="eyebrow">
            THE WORDS ARE THERE. LET’S FIND THEM.
          </span>
          <h1>
            Find a moment.{" "}
            <br />
            <em>Reconnect the context.</em>
          </h1>
          <p>
            Search the original conversations and extracted insights.{" "}
            <br />
            Sources first. No AI answer generation.
          </p>
        </header>
        <div role="search">
          <form
            noValidate
            className="historical-search"
            onSubmit={event => {
              void submit(event);
            }}
          >
            <label className="sr-only" htmlFor="knowledge-search">
              Search historical meetings
            </label>
            <div className="historical-search-row">
              <Search size={20} aria-hidden="true" />
              <input
                id="knowledge-search"
                type="search"
                placeholder="A requirement, a decision, a detail you remember…"
                enterKeyHint="search"
                value={question}
                onChange={e => setQuestion(e.target.value)}
                disabled={busy}
              />
              <Button type="submit" disabled={busy || !question.trim()}>
                {busy ? (
                  <Loading>Searching…</Loading>
                ) : (
                  <>
                    Search <ArrowRight size={16} aria-hidden="true" />
                  </>
                )}
              </Button>
            </div>
            <ScopeFilters value={filters} onChange={setFilters} disabled={busy} />
          </form>
        </div>
        {error != null && <ErrorState error={error} />}
        {result ? (
          <section className="search-results" aria-live="polite">
            <div className="section-heading">
              <h2>
                {result.results.length}{" "}
                {result.results.length === 1 ? "source" : "sources"} found
              </h2>
              <span className="small muted">For “{lastQuery}”</span>
            </div>
            {result.warnings.map((warning, i) => (
              <p key={i} className="notice">
                {warning}
              </p>
            ))}
            {result.results.length ? (
              result.results.map((hit, i) => {
                const chunk = hit.chunk;
                const excerpt = chunk.evidence[0]?.quote || chunk.content;
                return (
                  <article className="search-result" key={chunk.chunk_id}>
                    <div className="search-result-top">
                      <span className="source-type">
                        {humanize(chunk.source_type)}
                      </span>
                      <span>
                        {formatDate(chunk.meeting_date)}
                        {chunk.project_id ? ` · ${chunk.project_id}` : ""}
                      </span>
                    </div>
                    <Link
                      className="search-result-title"
                      to={`/meetings/${chunk.bot_id}`}
                    >
                      <h3>{chunk.meeting_title || "Untitled meeting"}</h3>
                      <ArrowUpRight size={17} aria-hidden="true" />
                    </Link>
                    <blockquote>{excerpt}</blockquote>
                    <div className="search-result-bottom">
                      <span>
                        {chunk.speakers.length
                          ? chunk.speakers.join(", ")
                          : "Speaker unavailable"}{" "}
                        · {timecode(chunk.start_time)}
                      </span>
                      <button
                        type="button"
                        className="evidence-button"
                        disabled={!chunk.evidence.length}
                        onClick={() =>
                          setSelection({
                            title: `Search result ${i + 1}`,
                            meetingTitle: chunk.meeting_title,
                            botId: chunk.bot_id,
                            relatedItem: chunk.source_item_id || undefined,
                            evidence: chunk.evidence,
                            verification: chunk.verification_status || undefined,
                          })
                        }
                      >
                        <Quote size={13} aria-hidden="true" />
                        View source
                        <ArrowUpRight size={13} aria-hidden="true" />
                      </button>
                    </div>
                  </article>
                );
              })
            ) : (
              <Empty
                icon={<Search size={24} />}
                title="No matching meeting knowledge"
                description="Try fewer keywords, a different scope, or index the meeting you want to search."
              />
            )}
          </section>
        ) : (
          <div className="search-welcome">
            <div className="empty-icon" aria-hidden="true">
              <Search size={26} />
            </div>
            <h2>Somewhere in the conversation…</h2>
            <p>
              Start with a phrase, topic or requirement ID.
              <br />
              Search runs only when you submit.
            </p>
          </div>
        )}
      </div>
      <EvidenceViewer selection={selection} onClose={() => setSelection(null)} />
    </div>
  );
}
