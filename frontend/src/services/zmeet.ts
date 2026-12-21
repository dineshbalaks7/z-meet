import { api, unwrapResponse } from "../lib/api";
import { extractBotId } from "../lib/format";
import { operationKey, runUserOperation, UncertainOperationError } from "../lib/operationGuard";
import type { ApiResponse } from "../types/api";
import type {
  IndexedMeeting,
  IndexJob,
  IntelligenceJob,
  IntelligenceReport,
  RagAnswer,
  RagFilters,
  SearchResult,
  ProcessingJob,
  NormalizedTranscript,
} from "../types/intelligence";

const reads = new Map<string, { value: unknown; expires: number }>();
const inFlight = new Map<string, Promise<unknown>>();

export function invalidateReads(prefix: string) {
  for (const key of reads.keys()) {
    if (key.startsWith(prefix)) reads.delete(key);
  }
}

export function clearReadCache() {
  reads.clear();
  inFlight.clear();
}

async function get<T>(path: string, fresh = false): Promise<T> {
  const cached = reads.get(path);
  if (!fresh && cached && cached.expires > Date.now()) {
    return cached.value as T;
  }
  if (inFlight.has(path)) return inFlight.get(path) as Promise<T>;
  const request = api
    .get<ApiResponse<T>>(path)
    .then(({ data }) => {
      const value = unwrapResponse(data);
      reads.set(path, { value, expires: Date.now() + 8000 });
      return value;
    })
    .finally(() => inFlight.delete(path));
  inFlight.set(path, request);
  return request;
}

async function post<T>(
  path: string,
  body: unknown,
  key: string,
  timeout = 180_000
): Promise<T> {
  return runUserOperation(key, async () => {
    const { data } = await api.post<ApiResponse<T>>(path, body, { timeout });
    return unwrapResponse(data);
  });
}

export async function listIndexedMeetings(fresh = false): Promise<IndexedMeeting[]> {
  const result: IndexedMeeting[] = [];
  let offset: number | null = 0;
  while (offset !== null) {
    const page: { meetings: IndexedMeeting[]; next_offset: number | null } =
      await get(`/meeting-rag/meetings?offset=${offset}&limit=100`, fresh);
    result.push(...page.meetings);
    if (page.next_offset !== null && page.next_offset <= offset) break;
    offset = page.next_offset;
  }
  return result;
}

export const getReport = (id: string, fresh = false) =>
  get<IntelligenceReport>(`/meeting-intelligence/${id}`, fresh);

export const getIntelligenceStatus = (id: string, fresh = true) =>
  get<IntelligenceJob>(`/meeting-intelligence/${id}/status`, fresh);

export const getIndexStatus = (id: string, fresh = true) =>
  get<IndexJob>(`/meeting-rag/${id}/index-status`, fresh);

export const getBotStatus = (id: string) =>
  get<unknown>(`/meeting-bot/${id}/status`, true);

export const getBotDetails = (id: string) =>
  get<unknown>(`/meeting-bot/${id}/details`, true);

export const getProcessingStatus = (id: string) =>
  get<ProcessingJob>(`/meeting-bot/${id}/processing`, true);

export const getStoredTranscript = (id: string) =>
  get<Pick<NormalizedTranscript, "segments" | "language_code" | "metadata" | "warnings">>(`/meeting-bot/${id}/transcript`, true);

export const startAutomaticProcessing = (id: string) =>
  post<ProcessingJob>(`/meeting-bot/${id}/process`, {}, operationKey("process", id), 15_000);

export const getRagHealth = () =>
  get<Record<string, unknown>>("/meeting-rag/health", true);

export async function joinMeeting(url: string, title?: string) {
  const key = operationKey("join", url);
  return runUserOperation(key, async () => {
    const { data } = await api.post<ApiResponse<unknown>>(
      "/meeting-bot/join",
      { meeting_url: url, title: title?.trim() || undefined, auto_process: true },
      { timeout: 75_000 }
    );
    const value = unwrapResponse(data);
    if (!extractBotId(value)) {
      throw new UncertainOperationError(
        key,
        "The join request was accepted without a usable bot ID. Check the provider before allowing another attempt."
      );
    }
    return value;
  });
}

export async function leaveMeeting(id: string) {
  const value = await post<unknown>(
    `/meeting-bot/${id}/leave`,
    {},
    operationKey("leave", id),
    45_000
  );
  invalidateReads(`/meeting-bot/${id}`);
  return value;
}

export async function syncMeetingMetadata(id: string) {
  const metadata = await post<{
    meeting_date?: string;
    duration_seconds?: number;
    started_at?: string;
    meeting_timezone?: string;
  }>(`/meeting-bot/${id}/sync-metadata`, {}, operationKey("metadata", id), 90_000);
  invalidateReads(`/meeting-bot/${id}`);
  invalidateReads(`/meeting-intelligence/${id}`);
  invalidateReads("/meeting-rag/");
  return metadata;
}

export async function generateIntelligence(id: string) {
  const value = await post<IntelligenceJob>(
    `/meeting-intelligence/${id}/generate`,
    {},
    operationKey("generate", id)
  );
  invalidateReads(`/meeting-intelligence/${id}`);
  return value;
}

export async function indexMeeting(id: string) {
  const value = await post<IndexJob>(
    `/meeting-rag/${id}/index`,
    {},
    operationKey("index", id)
  );
  invalidateReads("/meeting-rag/meetings");
  return value;
}

export const transcribeMeeting = (id: string) =>
  post<unknown>(
    `/meeting-bot/${id}/transcribe`,
    {},
    operationKey("transcribe", id),
    1_900_000
  );

export const downloadRecording = (id: string) =>
  runUserOperation(operationKey("download", id), async () => {
    const { data } = await api.post<{
      success: boolean;
      filename: string;
      status: string;
      file_size_bytes: number;
      message?: string;
    }>(`/meeting-bot/${id}/download-audio`, {}, { timeout: 150_000 });
    if (!data?.success) {
      throw new Error(data?.message || "Audio download failed.");
    }
    return data;
  });

export const askMeeting = (
  question: string,
  filters: RagFilters,
  answerLanguage: string
) =>
  post<RagAnswer>(
    "/meeting-rag/ask",
    { question, filters, answer_language: answerLanguage },
    operationKey("ask", JSON.stringify([question, filters, answerLanguage]))
  );

export const searchMeetings = (question: string, filters: RagFilters) =>
  post<SearchResult>(
    "/meeting-rag/search",
    { question, filters, limit: 15 },
    operationKey("search", JSON.stringify([question, filters]))
  );
