export const isUuid = (value: string) => /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(value);
export const humanize = (value?: string | null) => value ? value.replaceAll("_", " ").replace(/^./, c => c.toUpperCase()) : "Unknown";
export function timecode(value?: number | null): string {
  if (value == null || !Number.isFinite(value)) return "Time unavailable";
  const seconds = Math.floor(value);
  const hours = Math.floor(seconds / 3600);
  return `${hours ? `${hours}:` : ""}${String(Math.floor(seconds / 60) % 60).padStart(2, "0")}:${String(seconds % 60).padStart(2, "0")}`;
}
export function formatDate(value?: string | null) {
  if (!value) return "Date unavailable";
  const date = new Date(value.length === 10 ? `${value}T12:00:00` : value);
  return Number.isNaN(date.valueOf()) ? "Date unavailable" : date.toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" });
}
export function formatMeetingTime(value?: string | null, timezone?: string | null) {
  if (!value) return "Time unavailable";
  const date = new Date(value);
  if (Number.isNaN(date.valueOf())) return "Time unavailable";
  try {
    return date.toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit", timeZone: timezone || undefined, timeZoneName: "short" });
  } catch {
    return "Time unavailable";
  }
}
export function duration(value?: number | null) {
  if (value == null || !Number.isFinite(value) || value < 0) return "Duration unavailable";
  const seconds = Math.floor(value);
  const hours = Math.floor(seconds / 3600);
  const minutes = Math.floor(seconds / 60) % 60;
  return `${hours ? `${hours} hr ` : ""}${minutes} min${seconds % 60 ? ` ${seconds % 60} sec` : ""}`;
}
export function meetingPlatform(value: string): string | null {
  try { const url = new URL(value); if (url.protocol !== "https:") return null; const host = url.hostname.toLowerCase();
    if (host === "meet.google.com" && url.pathname.length > 1) return "Google Meet";
    if ((host === "zoom.us" || host.endsWith(".zoom.us")) && /\/(j|my|s)\//.test(url.pathname)) return "Zoom";
    if (["teams.microsoft.com", "teams.live.com", "teams.cloud.microsoft"].includes(host) && url.pathname.length > 1) return "Microsoft Teams";
  } catch { /* Invalid URL is reported inline by the form. */ } return null;
}
export function extractBotId(value: unknown): string | null {
  if (!value || typeof value !== "object") return null;
  const record = value as Record<string, unknown>;
  for (const key of ["bot_id", "id"]) if (typeof record[key] === "string" && isUuid(record[key])) return record[key];
  return extractBotId(record.data) || extractBotId(record.bot);
}
export function unwrapObject(value: unknown): Record<string, unknown> {
  if (!value || typeof value !== "object") return {};
  const record = value as Record<string, unknown>;
  return record.data && typeof record.data === "object" ? unwrapObject(record.data) : record;
}
export function botState(value: unknown): string | null {
  const record = unwrapObject(value);
  if (typeof record.status === "string") return record.status;
  if (record.status && typeof record.status === "object") {
    const nested = record.status as Record<string, unknown>;
    return typeof nested.code === "string" ? nested.code : typeof nested.status === "string" ? nested.status : null;
  } return typeof record.state === "string" ? record.state : null;
}
export const activeBotStates = new Set(["queued", "joining_call", "in_waiting_room", "in_call_not_recording", "in_call_recording", "recording_paused", "recording_resumed"]);
export const activeJob = (status?: string | null) => status === "pending" || status === "processing";
export const botLabels: Record<string, string> = { queued: "Queued", joining_call: "Joining meeting", in_waiting_room: "Waiting for admission", in_call_not_recording: "In meeting", in_call_recording: "Recording", recording_paused: "Recording paused", recording_resumed: "Recording", completed: "Meeting ended", failed: "Failed" };
