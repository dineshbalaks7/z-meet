import { api, unwrapResponse } from "../lib/api";
import type { ApiResponse, MeetingSummary } from "../types/api";

export async function getMeetings(
  signal?: AbortSignal
): Promise<MeetingSummary[]> {
  const { data } = await api.get<ApiResponse<MeetingSummary[]>>("/meetings", {
    signal,
  });
  return unwrapResponse(data);
}
