import axios from "axios";
import { env } from "../config/env";
import type { ApiResponse } from "../types/api";

export const api = axios.create({
  baseURL: env.apiBaseUrl,
  timeout: 10_000,
  headers: { Accept: "application/json" },
});

export function unwrapResponse<T>(response: ApiResponse<T>): T {
  if (!response.success || response.data === null) {
    throw new Error(response.message || "The request could not be completed.");
  }
  return response.data;
}

export function getApiErrorMessage(error: unknown): string {
  if (typeof error === "string" && error.trim()) {
    return error;
  }
  if (axios.isAxiosError<ApiResponse<unknown> & { detail?: string }>(error)) {
    if (error.response?.data?.message) {
      return error.response.data.message;
    }
    if (typeof error.response?.data?.detail === "string") {
      return error.response.data.detail;
    }
    if (error.code === "ECONNABORTED" || error.response?.status === 504 || error.response?.status === 408) {
      return "The request timed out. Check the operation status before trying again.";
    }
    return "Cannot reach the API. Check the backend and connection settings.";
  }
  return error instanceof Error
    ? error.message
    : "An unexpected error occurred.";
}
