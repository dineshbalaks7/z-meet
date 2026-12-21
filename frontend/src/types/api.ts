export interface ApiResponse<T> {
  success: boolean;
  message: string;
  data: T | null;
  error: { code: string; details: Record<string, string>[] } | null;
  request_id: string | null;
}

export interface HealthStatus {
  status: "ok";
  service: string;
  version: string;
}

export interface MeetingSummary {
  id: string;
  title: string;
  created_at: string;
  status: "pending" | "processing" | "completed" | "failed";
  language: string | null;
}
