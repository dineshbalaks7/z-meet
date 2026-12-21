import { useCallback, useEffect, useRef, useState } from "react";
import axios from "axios";
import {
  ArrowLeft,
  ArrowUpRight,
  AudioLines,
  CalendarDays,
  Clock3,
  Database,
  Download,
  FileText,
  Globe2,
  PhoneOff,
  RefreshCw,
  Sparkles,
  Users,
} from "lucide-react";
import { Link, useSearchParams } from "react-router-dom";
import { ChatWorkspace } from "../components/assistant/ChatWorkspace";
import { ProcessingTimeline } from "../components/meetings/ProcessingTimeline";
import type { ProcessingStage } from "../components/meetings/ProcessingTimeline";
import { ReportViewer, reportTabs } from "../components/reports/ReportViewer";
import type { ReportTab } from "../components/reports/ReportViewer";
import { TranscriptViewer } from "../components/reports/TranscriptViewer";
import { Button } from "../components/ui/Button";
import {
  CopyButton,
  Dialog,
  Empty,
  ErrorState,
  Loading,
  Skeleton,
  StatusBadge,
  useToast,
} from "../components/ui/Primitives";
import {
  activeBotStates,
  activeJob,
  botLabels,
  botState,
  duration,
  formatDate,
  formatMeetingTime,
  humanize,
  meetingPlatform,
  unwrapObject,
} from "../lib/format";
import { cacheTranscript, readTranscript } from "../lib/localStore";
import { normalizeReturnedTranscript } from "../lib/normalizeTranscript";
import { useWorkspace } from "../providers/WorkspaceProvider";
import {
  downloadRecording,
  generateIntelligence,
  getBotDetails,
  getBotStatus,
  getIndexStatus,
  getIntelligenceStatus,
  getReport,
  getProcessingStatus,
  getStoredTranscript,
  indexMeeting,
  leaveMeeting,
  syncMeetingMetadata,
  startAutomaticProcessing,
  transcribeMeeting,
} from "../services/zmeet";
import type {
  IndexJob,
  IntelligenceJob,
  IntelligenceReport,
  JobStatus,
  TranscriptSegment,
  ProcessingJob,
} from "../types/intelligence";

const unavailable = (error: unknown) =>
  axios.isAxiosError(error) &&
  (error.response?.status === 404 || error.response?.status === 409);

function validAudioUrl(details: unknown): string | null {
  const raw = unwrapObject(details);
  const audio = raw.audio;
  if (typeof audio !== "string") return null;
  try {
    const url = new URL(audio);
    return ["https:", "http:"].includes(url.protocol) ? audio : null;
  } catch {
    return null;
  }
}

export function LiveMeetingPage({ botId }: { botId: string }) {
  const [report, setReport] = useState<IntelligenceReport | null>(null);
  const [loading, setLoading] = useState(true);
  const [readError, setReadError] = useState<unknown>(null);
  const [actionError, setActionError] = useState<unknown>(null);
  const [intel, setIntel] = useState<IntelligenceJob | null>(null);
  const [index, setIndex] = useState<IndexJob | null>(null);
  const [serverTranscript, setServerTranscript] = useState(false);
  const [segments, setSegments] = useState<TranscriptSegment[]>([]);
  const [bot, setBot] = useState<string | null>(null);
  const [recording, setRecording] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [pollError, setPollError] = useState<unknown>(null);
  const [refreshVersion, setRefreshVersion] = useState(0);
  const [endDialogOpen, setEndDialogOpen] = useState(false);
  const [leaveRequested, setLeaveRequested] = useState(false);
  const [automation, setAutomation] = useState<ProcessingJob | null>(null);

  const { meetings, saveMeeting, refresh } = useWorkspace();
  const local = meetings.find(m => m.botId === botId);
  const localRef = useRef(local);
  const alive = useRef(true);
  const lock = useRef(false);
  const toast = useToast();
  const [params, setParams] = useSearchParams();

  useEffect(() => {
    localRef.current = local;
  });

  const requestedIntel = !!local?.intelligenceRequested;
  const requestedIndex = !!local?.indexRequested;

  const applyReport = useCallback(
    (value: IntelligenceReport) => {
      setReport(value);
      setSegments(value.transcript.segments);
      setServerTranscript(true);
      saveMeeting({
        botId,
        title: value.minutes.title,
        meetingDate: value.minutes.meeting_date,
        duration: value.minutes.duration_seconds,
        startedAt: value.minutes.started_at,
        meetingTimezone: typeof value.transcript.metadata.meeting_timezone === "string" ? value.transcript.metadata.meeting_timezone : undefined,
        language: value.transcript.language_code,
        reportAvailable: true,
        intelligenceRequested: false,
      });
    },
    [botId, saveMeeting]
  );

  const loadReport = useCallback(async () => {
    try {
      const value = await getReport(botId, true);
      if (!alive.current) return;
      applyReport(value);
    } catch (error) {
      if (!unavailable(error)) throw error;
    }
  }, [botId, applyReport]);

  const fetchMeetingData = useCallback(() => {
    void Promise.allSettled([
      getReport(botId, true).catch((error: unknown) => {
        if (unavailable(error)) return null;
        throw error;
      }),
      getIntelligenceStatus(botId),
      getIndexStatus(botId),
      readTranscript(botId),
      getProcessingStatus(botId),
      getStoredTranscript(botId),
    ]).then(results => {
      if (!alive.current) return;

      const [reportResult, intelligence, indexing, cached, processing, transcript] = results;
      if (processing.status === "fulfilled") {
        setAutomation(processing.value);
        if (processing.value.bot_status) setBot(processing.value.bot_status);
      }
      if (transcript.status === "fulfilled") {
        setServerTranscript(true);
        if (reportResult.status !== "fulfilled" || !reportResult.value) {
          setSegments(transcript.value.segments);
        }
      }
      if (reportResult.status === "fulfilled" && reportResult.value) {
        applyReport(reportResult.value);
      }
      if (intelligence.status === "fulfilled") {
        setIntel(intelligence.value);
        setServerTranscript(true);
        if (
          intelligence.value.status === "failed" ||
          intelligence.value.status === "completed"
        ) {
          saveMeeting({ botId, intelligenceRequested: false });
        }
      }
      if (indexing.status === "fulfilled") {
        setIndex(indexing.value);
        if (indexing.value.status === "completed") {
          saveMeeting({ botId, indexed: true, indexRequested: false });
        } else if (indexing.value.status === "failed") {
          saveMeeting({ botId, indexRequested: false });
        }
      }
      if (cached.status === "fulfilled" && cached.value) {
        setSegments(previous =>
          previous.length ? previous : normalizeReturnedTranscript(cached.value)
        );
      }
      const failed = results.find(
        (r): r is PromiseRejectedResult =>
          r.status === "rejected" && !unavailable(r.reason)
      );
      if (failed) setReadError(failed.reason);
      setLoading(false);
      setRefreshVersion(v => v + 1);
    });
  }, [botId, applyReport, saveMeeting]);

  const reload = useCallback(() => {
    setReadError(null);
    setPollError(null);
    setLoading(true);
    fetchMeetingData();
  }, [fetchMeetingData]);

  useEffect(() => {
    alive.current = true;
    fetchMeetingData();
    if (localRef.current?.botRequested && !localRef.current.reportAvailable) {
      void getBotStatus(botId)
        .then(value => {
          if (!alive.current) return;
          const nextBot = botState(value);
          setBot(nextBot);
          if (nextBot === "completed") {
            void getBotDetails(botId)
              .then(details => {
                if (!alive.current) return;
                const audio = validAudioUrl(details);
                if (audio) setRecording(audio);
              })
              .catch(() => undefined);
          }
        })
        .catch(() => undefined);
    }
    return () => {
      alive.current = false;
    };
  }, [botId, fetchMeetingData]);

  const automationStatus = automation?.status;
  useEffect(() => {
    if (automationStatus !== "running") return;
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout>;
    let lastStage: string | null = null;
    const tick = async () => {
      try {
        const value = await getProcessingStatus(botId);
        if (cancelled) return;
        setAutomation(value);
        if (value.bot_status) setBot(value.bot_status);
        if (lastStage !== value.stage || value.status !== "running") {
          lastStage = value.stage;
          fetchMeetingData();
        }
        if (value.status === "running") timer = setTimeout(() => { void tick(); }, 4000);
      } catch (error) {
        if (!cancelled) setPollError(error);
      }
    };
    timer = setTimeout(() => { void tick(); }, 1000);
    return () => { cancelled = true; clearTimeout(timer); };
  }, [botId, automationStatus, fetchMeetingData]);

  const intelStatus = intel?.status;
  const indexStatus = index?.status;

  useEffect(() => {
    if (
      !intelStatus ||
      !(
        intelStatus === "processing" ||
        (intelStatus === "pending" && requestedIntel)
      )
    ) {
      return;
    }
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout>;
    const tick = async () => {
      try {
        const value = await getIntelligenceStatus(botId);
        if (cancelled) return;
        setIntel(value);
        if (value.status === "completed") {
          saveMeeting({ botId, intelligenceRequested: false });
          await loadReport();
        } else if (value.status === "failed") {
          saveMeeting({ botId, intelligenceRequested: false });
        } else {
          timer = setTimeout(() => {
            void tick();
          }, 5000);
        }
      } catch (error) {
        if (!cancelled) setPollError(error);
      }
    };
    timer = setTimeout(() => {
      void tick();
    }, 5000);
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [
    botId,
    intelStatus,
    requestedIntel,
    loadReport,
    saveMeeting,
    refreshVersion,
  ]);

  useEffect(() => {
    if (
      !indexStatus ||
      !(
        indexStatus === "processing" ||
        (indexStatus === "pending" && requestedIndex)
      )
    ) {
      return;
    }
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout>;
    const tick = async () => {
      try {
        const value = await getIndexStatus(botId);
        if (cancelled) return;
        setIndex(value);
        if (value.status === "completed") {
          saveMeeting({ botId, indexed: true, indexRequested: false });
          refresh();
        } else if (value.status === "failed") {
          saveMeeting({ botId, indexRequested: false });
        } else {
          timer = setTimeout(() => {
            void tick();
          }, 5000);
        }
      } catch (error) {
        if (!cancelled) setPollError(error);
      }
    };
    timer = setTimeout(() => {
      void tick();
    }, 5000);
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [
    botId,
    indexStatus,
    requestedIndex,
    saveMeeting,
    refresh,
    refreshVersion,
  ]);

  useEffect(() => {
    if (
      automationStatus === "running" ||
      !bot ||
      !activeBotStates.has(bot) ||
      ((report || serverTranscript) && !leaveRequested)
    ) return;
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout>;
    const tick = async () => {
      try {
        const value = botState(await getBotStatus(botId));
        if (cancelled) return;
        setBot(value);
        if (value) saveMeeting({ botId, botStatus: value });
        if (value && activeBotStates.has(value)) {
          timer = setTimeout(() => {
            void tick();
          }, 8000);
        } else if (value === "completed") {
          const details = await getBotDetails(botId).catch(() => null);
          if (!cancelled && details) {
            const audio = validAudioUrl(details);
            if (audio) setRecording(audio);
          }
        }
      } catch (error) {
        if (!cancelled) setPollError(error);
      }
    };
    timer = setTimeout(() => {
      void tick();
    }, 8000);
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [botId, bot, report, serverTranscript, saveMeeting, refreshVersion, leaveRequested, automationStatus]);

  async function action(name: string, task: () => Promise<void>) {
    if (lock.current) return;
    lock.current = true;
    setBusy(name);
    setActionError(null);
    try {
      await task();
    } catch (error) {
      if (alive.current) setActionError(error);
    } finally {
      lock.current = false;
      if (alive.current) setBusy(null);
    }
  }

  function checkBot() {
    void action("check", async () => {
      const [status, details] = await Promise.all([
        getBotStatus(botId),
        getBotDetails(botId),
      ]);
      if (!alive.current) return;
      const value = botState(status);
      setBot(value);
      const audio = validAudioUrl(details);
      if (audio) setRecording(audio);
      const raw = unwrapObject(details);
      const urlPlatform =
        typeof raw.meeting_url === "string"
          ? meetingPlatform(raw.meeting_url)
          : null;
      saveMeeting({
        botId,
        ...(value ? { botStatus: value } : {}),
        ...(urlPlatform && !local?.platform ? { platform: urlPlatform } : {}),
      });
      toast("Meeting status checked");
    });
  }

  function endMeeting() {
    if (!bot || !activeBotStates.has(bot) || leaveRequested) return;
    void action("leave", async () => {
      await leaveMeeting(botId);
      if (!alive.current) return;
      setLeaveRequested(true);
      setEndDialogOpen(false);
      setRefreshVersion(value => value + 1);
      toast("Z-Meet is leaving the meeting. Recording will stop.");
    });
  }

  function syncTiming() {
    void action("metadata", async () => {
      const metadata = await syncMeetingMetadata(botId);
      if (!alive.current) return;
      saveMeeting({
        botId,
        ...(metadata.meeting_date ? { meetingDate: metadata.meeting_date } : {}),
        ...(metadata.duration_seconds != null ? { duration: metadata.duration_seconds } : {}),
        ...(metadata.started_at ? { startedAt: metadata.started_at } : {}),
        ...(metadata.meeting_timezone ? { meetingTimezone: metadata.meeting_timezone } : {}),
      });
      await loadReport();
      refresh();
      toast(metadata.meeting_date ? "Meeting date and time synchronized" : "Meeting service has not supplied a start date yet");
    });
  }

  const automatic = automation?.status === "running";
  const autoTranscript = !!automation && ["intelligence", "indexing", "completed"].includes(automation.stage);
  const hasTranscript = serverTranscript || !!segments.length || !!report || autoTranscript;
  const intelActive =
    (automatic && automation.stage === "intelligence") || intel?.status === "processing" ||
    (intel?.status === "pending" && requestedIntel);
  const indexActive =
    (automatic && automation.stage === "indexing") || index?.status === "processing" ||
    (index?.status === "pending" && requestedIndex);
  const indexed = index?.status === "completed" || !!local?.indexed;
  const stageStatus = (
    job: IntelligenceJob | IndexJob | null,
    accepted: boolean,
    completed = false
  ): JobStatus =>
    completed
      ? "completed"
      : job?.status === "failed"
        ? "failed"
        : job?.status === "processing" || (job?.status === "pending" && accepted)
          ? "processing"
          : "pending";

  const stages: ProcessingStage[] = [
    {
      title: "Meeting bot",
      status:
        bot === "failed"
          ? "failed"
          : bot === "completed"
            ? "completed"
            : bot && activeBotStates.has(bot)
              ? "processing"
              : "pending",
      detail: bot
        ? botLabels[bot] || humanize(bot)
        : "Check the bot for its latest state.",
    },
    {
      title: "Recording",
      status:
        bot === "completed"
          ? "completed"
          : [
                "in_call_recording",
                "recording_resumed",
                "recording_paused",
              ].includes(bot || "")
            ? "processing"
            : "pending",
      detail: recording
        ? "A recording URL is available."
        : "Available after the bot finishes recording.",
    },
    {
      title: "Audio retrieval",
      status:
        local?.audioRetrieved || hasTranscript
          ? "completed"
          : busy === "audio" || (automatic && automation.stage === "transcribing")
            ? "processing"
            : "pending",
      detail: hasTranscript
        ? "Audio was processed for the stored transcript."
        : "Also handled by the transcription action.",
    },
    {
      title: "Transcription",
      status: hasTranscript
        ? "completed"
        : busy === "transcribe" || (automatic && automation.stage === "transcribing")
          ? "processing"
          : "pending",
      detail: hasTranscript
        ? "A completed transcript is available."
        : automatic ? "Starts automatically when the recording is available." : "Enable automatic processing or transcribe this recording.",
    },
    {
      title: "Meeting intelligence",
      status: intelActive ? "processing" : stageStatus(intel, requestedIntel, !!report || automation?.stage === "indexing" || automation?.stage === "completed"),
      detail: report
        ? "Stored report ready to review."
        : intel?.error || "Generate from the existing completed transcript.",
    },
    {
      title: "Knowledge indexing",
      status: indexActive ? "processing" : stageStatus(index, requestedIndex, indexed),
      detail: indexed
        ? `${
            index?.indexed_chunks != null
              ? `${index.indexed_chunks} source chunks indexed.`
              : "Meeting knowledge is indexed."
          }`
        : index?.error || "Index when you’re ready to search or ask questions.",
    },
  ];

  const tabValue = params.get("tab");
  const tab: ReportTab =
    tabValue && tabValue in reportTabs ? (tabValue as ReportTab) : "overview";

  function chooseTab(value: ReportTab, segment?: string) {
    const next = new URLSearchParams(params);
    next.set("tab", value);
    if (segment) next.set("segment", segment);
    else next.delete("segment");
    setParams(next, { replace: true });
  }

  if (loading && !report) {
    return (
      <div className="meeting-loading">
        <span className="eyebrow">OPENING YOUR MEETING</span>
        <Skeleton rows={6} />
      </div>
    );
  }

  return (
    <div className="meeting-detail-page">
      <Link className="back-link" to="/meetings">
        <ArrowLeft size={15} aria-hidden="true" />
        All meetings
      </Link>
      <header className="meeting-header">
        <div className="meeting-header-top">
          <span className="eyebrow">YOUR MEETING, MADE MEANINGFUL</span>
          <StatusBadge
            value={
              report
                ? "completed"
                : intelActive || indexActive || busy === "transcribe"
                  ? "processing"
                  : bot === "failed"
                    ? "failed"
                    : "pending"
            }
          >
            {report
              ? "Report ready"
              : intelActive
                ? "Generating intelligence"
                : indexActive
                  ? "Indexing knowledge"
                  : busy === "transcribe"
                    ? "Transcribing"
                    : bot
                      ? botLabels[bot] || humanize(bot)
                      : "Ready for the next step"}
          </StatusBadge>
        </div>
        <h1>{report?.minutes.title || local?.title || "Untitled meeting"}</h1>
        <div className="meeting-meta">
          <span>
            <Clock3 size={15} aria-hidden="true" />
            {formatMeetingTime(
              report?.minutes.started_at || local?.startedAt,
              typeof report?.transcript.metadata.meeting_timezone === "string"
                ? report.transcript.metadata.meeting_timezone
                : local?.meetingTimezone
            )}
          </span>
          <span>
            <CalendarDays size={15} aria-hidden="true" />
            {formatDate(report?.minutes.meeting_date || local?.meetingDate)}
          </span>
          <span>
            <Clock3 size={15} aria-hidden="true" />
            {duration(report?.minutes.duration_seconds ?? local?.duration)}
          </span>
          <span>
            <AudioLines size={15} aria-hidden="true" />
            {local?.platform || "Platform unavailable"}
          </span>
          {segments.length > 0 && (
            <span>
              <Users size={15} aria-hidden="true" />
              {
                new Set(segments.flatMap(s => (s.speaker ? [s.speaker] : [])))
                  .size
              }{" "}
              labelled speakers
            </span>
          )}
          {report?.transcript.language_code && (
            <span>
              <Globe2 size={15} aria-hidden="true" />
              {report.transcript.language_code}
            </span>
          )}
        </div>
        <div className="meeting-actions">
          {bot && activeBotStates.has(bot) && (
            <Button
              variant="secondary"
              disabled={!!busy || leaveRequested}
              onClick={() => {
                setActionError(null);
                setEndDialogOpen(true);
              }}
            >
              <PhoneOff size={15} aria-hidden="true" />
              {leaveRequested ? "Ending meeting..." : "End meeting"}
            </Button>
          )}
          {report && (
            <Button
              variant="secondary"
              onClick={() => chooseTab("transcript")}
            >
              <FileText size={15} aria-hidden="true" />
              View transcript
            </Button>
          )}
          {hasTranscript && !report && !automatic && (
            <Button
              disabled={!!busy || intelActive}
              onClick={() => {
                void action("generate", async () => {
                  const value = await generateIntelligence(botId);
                  saveMeeting({
                    botId,
                    intelligenceRequested: activeJob(value.status),
                  });
                  if (alive.current) {
                    setIntel(value);
                    if (value.status === "completed") await loadReport();
                  }
                });
              }}
            >
              <Sparkles size={15} aria-hidden="true" />
              {intelActive
                ? "Generating intelligence…"
                : intel?.status === "failed"
                  ? "Retry intelligence"
                  : "Generate intelligence"}
            </Button>
          )}
          {hasTranscript && !indexed && !automatic && (
            <Button
              variant={report ? "primary" : "secondary"}
              disabled={!!busy || indexActive}
              onClick={() => {
                void action("index", async () => {
                  const value = await indexMeeting(botId);
                  saveMeeting({
                    botId,
                    indexRequested: activeJob(value.status),
                    indexed: value.status === "completed",
                  });
                  if (alive.current) setIndex(value);
                });
              }}
            >
              <Database size={15} aria-hidden="true" />
              {indexActive
                ? "Indexing knowledge…"
                : index?.status === "failed"
                  ? "Retry indexing"
                  : "Index meeting"}
            </Button>
          )}
          {indexed && (
            <Link
              className="btn btn-secondary"
              to={`/assistant?meeting=${botId}`}
            >
              Ask about meeting
              <ArrowUpRight size={14} aria-hidden="true" />
            </Link>
          )}
          {report && (
            <Button
              variant="secondary"
              onClick={() => {
                const url = URL.createObjectURL(
                  new Blob([JSON.stringify(report, null, 2)], {
                    type: "application/json",
                  })
                );
                const anchor = document.createElement("a");
                anchor.href = url;
                anchor.download = `z-meet-${botId}.json`;
                anchor.click();
                setTimeout(() => URL.revokeObjectURL(url), 1000);
                toast("Stored report saved as JSON");
              }}
            >
              <Download size={15} aria-hidden="true" />
              Save JSON
            </Button>
          )}
          <CopyButton label="Copy meeting link" text={window.location.href} />
        </div>
      </header>
      <Dialog
        open={endDialogOpen}
        title="End meeting recording?"
        onClose={() => {
          if (!busy) setEndDialogOpen(false);
        }}
      >
        <p>
          Z-Meet will stop recording and leave this meeting. The call will
          continue for other attendees.
        </p>
        <p className="small muted">
          {automatic ? "The recording will be processed automatically once it becomes available." : "You can process the recording once it becomes available."} If
          recording has not started, no recording will be saved.
        </p>
        {actionError != null && <ErrorState compact error={actionError} />}
        <div className="meeting-actions">
          <Button
            variant="secondary"
            disabled={!!busy}
            onClick={() => setEndDialogOpen(false)}
          >
            Keep meeting running
          </Button>
          <Button disabled={!!busy} onClick={endMeeting}>
            <PhoneOff size={15} aria-hidden="true" />
            {busy === "leave" ? "Ending meeting..." : "End meeting"}
          </Button>
        </div>
      </Dialog>
      {automatic && (
        <p className="notice" role="status">
          Automatic processing is on. Z-Meet will transcribe the recording,
          prepare your report and index the meeting. You can close this page;
          keep the backend running.
        </p>
      )}
      {automation?.error && <ErrorState error={automation.error} compact />}
      {leaveRequested && bot && activeBotStates.has(bot) && (
        <p className="notice" role="status">
          Bot departure requested. Waiting for the meeting service to confirm
          that recording has ended.
        </p>
      )}
      {readError != null && <ErrorState error={readError} retry={reload} />}
      {actionError != null && !endDialogOpen && <ErrorState error={actionError} />}
      {pollError != null && (
        <ErrorState compact error={pollError} retry={reload} />
      )}
      {busy && (
        <div className="operation-status">
          <Loading>
            {busy === "transcribe"
              ? "Transcribing the recording. This request can take several minutes."
              : busy === "leave"
                ? "Asking Z-Meet to stop recording and leave..."
                : busy === "metadata"
                  ? "Synchronizing meeting date and time..."
                : busy === "generate"
                  ? "Submitting the intelligence job…"
                  : busy === "index"
                    ? "Submitting the indexing job…"
                    : "Checking the meeting…"}
          </Loading>
        </div>
      )}
      <details className="processing-details" open={!report}>
        <summary>
          <span>
            <span className="processing-label-dot" aria-hidden="true" />
            Meeting processing
          </span>
          <span>{automatic ? "Processing automatically" : report ? "Review stages" : "Meeting progress"}</span>
        </summary>
        <div className="processing-body">
          <ProcessingTimeline stages={stages} />
          <div className="processing-actions">
            {(!automation || ((automation.status === "failed" || automation.status === "needs_attention") && automation.stage !== "transcribing")) && (
              <Button disabled={!!busy} onClick={() => {
                void action("process", async () => {
                  const value = await startAutomaticProcessing(botId);
                  if (!alive.current) return;
                  setAutomation(value);
                  saveMeeting({ botId, automaticProcessing: true });
                  toast("Automatic meeting processing enabled");
                });
              }}>
                <Sparkles size={15} aria-hidden="true" />
                {automation ? "Resume automatic processing" : "Process automatically"}
              </Button>
            )}
            <Button variant="secondary" disabled={!!busy || automatic} onClick={syncTiming}>
              <CalendarDays size={14} aria-hidden="true" />
              Sync date &amp; time
            </Button>
            <Button variant="secondary" disabled={!!busy} onClick={checkBot}>
              <RefreshCw size={14} aria-hidden="true" />
              Check bot &amp; recording
            </Button>
            <Button
              variant="secondary"
              disabled={!!busy}
              onClick={reload}
            >
              <RefreshCw size={14} aria-hidden="true" />
              Refresh stored status
            </Button>
            {!hasTranscript && !automatic && automation?.status !== "needs_attention" && (
              <Button
                disabled={!!busy || !recording}
                onClick={() => {
                  void action("transcribe", async () => {
                    const value = await transcribeMeeting(botId);
                    await cacheTranscript(botId, value);
                    saveMeeting({ botId, audioRetrieved: true });
                    if (alive.current) {
                      setSegments(normalizeReturnedTranscript(value));
                      setServerTranscript(true);
                      toast("Transcription completed");
                    }
                  });
                }}
              >
                <AudioLines size={15} aria-hidden="true" />
                Transcribe recording
              </Button>
            )}
            {recording && !local?.audioRetrieved && !hasTranscript && !automatic && (
              <Button
                variant="ghost"
                disabled={!!busy}
                onClick={() => {
                  void action("audio", async () => {
                    await downloadRecording(botId);
                    saveMeeting({ botId, audioRetrieved: true });
                    toast("Audio retrieved on the server");
                  });
                }}
              >
                Retrieve audio separately
              </Button>
            )}
          </div>
          {!hasTranscript && !recording && !automatic && (
            <p className="small muted">
              Check bot &amp; recording first to verify a recording URL is
              available before transcribing.
            </p>
          )}
          <p className="small muted">
            New meetings are processed automatically after recording ends.
            End meeting stops the Z-Meet bot;
            other attendees can continue their call.
          </p>
          {recording && (
            <details className="recording-preview">
              <summary>Listen to available recording</summary>
              <audio controls preload="none" src={recording}>
                Your browser does not support audio playback.
              </audio>
            </details>
          )}
          {index?.metrics.total_seconds != null &&
            Number(index.metrics.total_seconds) > 0 && (
              <p className="small muted">
                Last indexing run:{" "}
                {Number(index.metrics.total_seconds).toFixed(1)} seconds.
              </p>
            )}
        </div>
      </details>
      {report ? (
        <>
          <div className="stored-report-note">
            <FileText size={13} aria-hidden="true" />
            Stored report · opening sections never regenerates it.
          </div>
          {report.warnings.length > 0 && (
            <details className="report-warnings">
              <summary>Report notes ({report.warnings.length})</summary>
              {report.warnings.map((warning, i) => (
                <p key={i}>{warning}</p>
              ))}
            </details>
          )}
          <ReportViewer
            key={botId}
            report={report}
            initialTab={tab}
            selectedSegment={params.get("segment")}
            onTabChange={chooseTab}
            ask={<ChatWorkspace botId={botId} embedded />}
          />
        </>
      ) : segments.length ? (
        <div className="transcript-only">
          <p className="notice">
            Transcription is complete. {automatic ? "Your meeting report and searchable knowledge are being prepared automatically." : "You can review the transcript or generate a meeting report."}
          </p>
          <TranscriptViewer segments={segments} />
        </div>
      ) : (
        <Empty
          icon={<FileText size={26} />}
          title={
            automatic ? "Your meeting is being prepared." : hasTranscript
              ? "Your transcript is ready for the next step."
              : "A good report begins with the conversation."
          }
          description={
            automatic
              ? hasTranscript ? "Transcription is complete. Your report and searchable meeting knowledge are being prepared." : "Z-Meet is waiting for the recording. Transcription and your report will follow automatically."
              : hasTranscript
              ? "Your transcript is saved. Refresh stored status to load it, or generate a report for meeting insights."
              : "Check the bot and recording, then transcribe when the recording is available. Existing completed work will be reused."
          }
        />
      )}
    </div>
  );
}
