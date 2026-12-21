import { api, unwrapResponse } from "../lib/api";
import type { ApiResponse, HealthStatus } from "../types/api";

export async function getHealth(signal?: AbortSignal): Promise<HealthStatus> {
  const { data } = await api.get<ApiResponse<HealthStatus>>("/health", {
    signal,
  });
  return unwrapResponse(data);
}
