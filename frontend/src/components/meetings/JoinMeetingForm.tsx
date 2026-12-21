import { useEffect, useId, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { ArrowRight, Link2, ShieldCheck } from "lucide-react";
import { extractBotId, meetingPlatform } from "../../lib/format";
import {
  operationKey,
  UncertainOperationError,
  unsettledOperation,
} from "../../lib/operationGuard";
import { joinMeeting } from "../../services/zmeet";
import { useWorkspace } from "../../providers/WorkspaceProvider";
import { Button } from "../ui/Button";
import { Dialog, ErrorState, Loading } from "../ui/Primitives";

export function JoinMeetingForm({ compact = false }: { compact?: boolean }) {
  const [url, setUrl] = useState("");
  const [title, setTitle] = useState("");
  const [pendingMeeting, setPendingMeeting] = useState<{ url: string; platform: string } | null>(null);
  const [validation, setValidation] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [, setAckTick] = useState(0);
  const locked = useRef(false);
  const mounted = useRef(true);
  const inputRef = useRef<HTMLInputElement>(null);
  const titleInputRef = useRef<HTMLInputElement>(null);
  const navigate = useNavigate();
  const { saveMeeting } = useWorkspace();

  const inputId = useId();
  const titleId = useId();
  const errorId = useId();
  const guidanceId = useId();

  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
    };
  }, []);

  useEffect(() => {
    if (pendingMeeting) titleInputRef.current?.focus();
  }, [pendingMeeting]);

  const trimmed = url.trim();
  const joinKey = trimmed ? operationKey("join", trimmed) : null;
  const isUnsettled = !!(joinKey && unsettledOperation(joinKey));

  function openTitlePrompt(event: React.FormEvent) {
    event.preventDefault();
    if (locked.current || pendingMeeting) return;
    const value = url.trim();
    const platform = meetingPlatform(value);
    if (!platform) {
      setValidation(
        "Enter a valid HTTPS Google Meet, Microsoft Teams or Zoom meeting link."
      );
      inputRef.current?.focus();
      return;
    }
    const key = operationKey("join", value);
    if (unsettledOperation(key)) {
      setError(new UncertainOperationError(key));
      return;
    }

    setValidation("");
    setError(null);
    setPendingMeeting({ url: value, platform });
  }

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (locked.current || !pendingMeeting) return;
    const { url: value, platform } = pendingMeeting;
    const meetingTitle = title.trim();
    const key = operationKey("join", value);
    if (unsettledOperation(key)) {
      setError(new UncertainOperationError(key));
      return;
    }
    setError(null);
    locked.current = true;
    setBusy(true);
    try {
      const result = await joinMeeting(value, meetingTitle);
      const botId = extractBotId(result);
      if (!botId) {
        throw new UncertainOperationError(
          key,
          "The join request returned without a bot ID. Check the provider before submitting again."
        );
      }
      saveMeeting({
        botId,
        platform,
        meetingUrl: value,
        title: meetingTitle || null,
        botRequested: true,
        automaticProcessing: !!(result && typeof result === "object" && "automatic_processing" in result),
      });
      if (mounted.current) {
        setPendingMeeting(null);
        navigate(`/meetings/${botId}`);
      }
    } catch (reason) {
      if (mounted.current) setError(reason);
    } finally {
      locked.current = false;
      if (mounted.current) setBusy(false);
    }
  }

  const errorNotice = error != null ? (
    <ErrorState
      error={error}
      compact
      uncertainKey={isUnsettled ? joinKey : null}
      onAcknowledge={() => {
        setError(null);
        setAckTick(v => v + 1);
      }}
    />
  ) : isUnsettled && joinKey ? (
    <ErrorState
      error={new UncertainOperationError(joinKey)}
      compact
      uncertainKey={joinKey}
      onAcknowledge={() => setAckTick(v => v + 1)}
    />
  ) : null;

  return (
    <>
    <form
      noValidate
      className={`join-form ${compact ? "compact" : ""}`}
      onSubmit={openTitlePrompt}
    >
      <label className="field-label" htmlFor={inputId}>
        {compact ? "A good place to start" : "Meeting link"}
      </label>
      <div className="meeting-input-row">
        <div className="meeting-url-field">
          <Link2 size={18} aria-hidden="true" />
          <input
            ref={inputRef}
            id={inputId}
            type="url"
            placeholder="Paste a Google Meet, Teams or Zoom link…"
            autoComplete="off"
            autoCapitalize="none"
            autoCorrect="off"
            spellCheck={false}
            enterKeyHint="go"
            value={url}
            onChange={e => {
              setUrl(e.target.value);
              setValidation("");
              if (error) setError(null);
            }}
            aria-invalid={!!validation}
            aria-describedby={validation ? errorId : guidanceId}
            disabled={busy || !!pendingMeeting}
          />
        </div>
        <Button type="submit" disabled={busy || isUnsettled || !!pendingMeeting}>
          {busy ? (
            <Loading>Requesting bot…</Loading>
          ) : (
            <>
              Continue
              <ArrowRight size={16} aria-hidden="true" />
            </>
          )}
        </Button>
      </div>
      {validation && (
        <p id={errorId} className="field-error" role="alert">
          {validation}
        </p>
      )}
      <p className="consent-note" id={guidanceId}>
        <ShieldCheck size={14} aria-hidden="true" />
        Let participants know you’re recording and make sure you have their
        permission.
      </p>
      <p className="small muted">
        After recording ends, Z-Meet automatically transcribes the audio,
        generates the report and indexes the meeting for questions.
      </p>
      {!pendingMeeting && errorNotice}
    </form>
    <Dialog
      open={!!pendingMeeting}
      title="Name your meeting"
      onClose={() => {
        if (!locked.current) setPendingMeeting(null);
      }}
    >
      <form className="join-form" noValidate onSubmit={event => { void submit(event); }}>
        <p className="muted">Give this meeting a name so it is easy to find later.</p>
        <label className="field-label" htmlFor={titleId}>
          Meeting title <span className="muted">(optional)</span>
        </label>
        <input
          ref={titleInputRef}
          id={titleId}
          className="input"
          type="text"
          placeholder="e.g. Sprint planning or client requirements"
          maxLength={500}
          autoComplete="off"
          enterKeyHint="go"
          value={title}
          onChange={event => setTitle(event.target.value)}
          disabled={busy}
        />
        {errorNotice}
        <div className="meeting-actions">
          <Button variant="secondary" disabled={busy} onClick={() => setPendingMeeting(null)}>
            Cancel
          </Button>
          <Button type="submit" disabled={busy || isUnsettled}>
            {busy ? <Loading>Requesting bot…</Loading> : <>Join meeting <ArrowRight size={16} aria-hidden="true" /></>}
          </Button>
        </div>
      </form>
    </Dialog>
    </>
  );
}
