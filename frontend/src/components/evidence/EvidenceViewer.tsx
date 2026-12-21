import { ArrowUpRight, Quote, X } from "lucide-react";
import { Link } from "react-router-dom";
import type { Evidence } from "../../types/intelligence";
import { timecode } from "../../lib/format";
import { Dialog, IconButton, useMediaQuery } from "../ui/Primitives";

export interface EvidenceSelection {
  evidence: Evidence[];
  title: string;
  verification?: string;
  meetingTitle?: string | null;
  botId?: string;
  relatedItem?: string;
  onJump?: (segmentId: string) => void;
}

function EvidenceContent({ selection }: { selection: EvidenceSelection }) {
  return (
    <div className="evidence-content">
      <div className="eyebrow">The original conversation</div>
      <h3>{selection.title}</h3>
      {selection.meetingTitle && (
        <p className="muted small">{selection.meetingTitle}</p>
      )}
      {selection.relatedItem && (
        <span className="reference-id">{selection.relatedItem}</span>
      )}
      {selection.verification && (
        <p className="verification-note">
          {selection.verification === "evidence_matched" ||
          selection.verification === "citation_matched"
            ? "Source references matched · review the quote in context"
            : "Unverified · review the original source"}
        </p>
      )}
      {selection.evidence.map((e, i) => (
        <article className="evidence-quote" key={`${e.segment_id}-${i}`}>
          <Quote size={19} aria-hidden="true" />
          <blockquote>{e.quote}</blockquote>
          <div className="evidence-meta">
            <strong>{e.speaker || "Speaker unavailable"}</strong>
            <span>
              {timecode(e.start_time)}
              {e.end_time != null ? `–${timecode(e.end_time)}` : ""}
            </span>
          </div>
          <span className="reference-id">{e.segment_id}</span>
          {selection.onJump ? (
            <button
              type="button"
              className="text-button"
              onClick={() => selection.onJump?.(e.segment_id)}
            >
              View in transcript <ArrowUpRight size={14} aria-hidden="true" />
            </button>
          ) : selection.botId ? (
            <Link
              className="text-button"
              to={`/meetings/${selection.botId}?tab=transcript&segment=${encodeURIComponent(
                e.segment_id
              )}`}
            >
              Open transcript <ArrowUpRight size={14} aria-hidden="true" />
            </Link>
          ) : null}
        </article>
      ))}
      <p className="small muted">
        Evidence stays in its original language. Speaker labels are not assumed
        to be real names.
      </p>
    </div>
  );
}

export function EvidenceViewer({
  selection,
  onClose,
}: {
  selection: EvidenceSelection | null;
  onClose: () => void;
}) {
  const wide = useMediaQuery("(min-width: 1200px)");
  if (!selection) return null;

  if (wide) {
    return (
      <aside
        className="evidence-panel"
        aria-label="Supporting evidence"
        onKeyDown={event => {
          if (event.key === "Escape") onClose();
        }}
      >
        <header className="dialog-header">
          <span className="eyebrow">Supporting evidence</span>
          <IconButton label="Close evidence" onClick={onClose}>
            <X size={19} aria-hidden="true" />
          </IconButton>
        </header>
        <EvidenceContent selection={selection} />
      </aside>
    );
  }

  return (
    <Dialog drawer open title="Supporting evidence" onClose={onClose}>
      <EvidenceContent selection={selection} />
    </Dialog>
  );
}

export function EvidenceButton({
  evidence,
  onClick,
}: {
  evidence: Evidence[];
  onClick: () => void;
}) {
  return evidence.length ? (
    <button type="button" className="evidence-button" onClick={onClick}>
      <Quote size={13} aria-hidden="true" />
      View evidence <span>{evidence.length}</span>
    </button>
  ) : (
    <span className="small muted">No supporting evidence</span>
  );
}
