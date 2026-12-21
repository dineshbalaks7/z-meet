import { AxiosError } from "axios";
import type { AxiosResponse, InternalAxiosRequestConfig } from "axios";
import { render } from "@testing-library/react";
import { createMemoryRouter, RouterProvider } from "react-router-dom";
import { vi } from "vitest";
import { routes } from "../app/router";
import { ToastProvider } from "../components/ui/Primitives";
import { sampleBotId, sampleReport } from "../demo/sample";
import { api } from "../lib/api";
import { ThemeProvider } from "../providers/ThemeProvider";
import type { IntelligenceReport, RagAnswer, SearchResult } from "../types/intelligence";

export interface RecordedCall {
  method: string;
  url: string;
  data: unknown;
}

export type MockHandler = (
  config: InternalAxiosRequestConfig,
  body: unknown
) => Promise<unknown> | unknown;

export function envelope<T>(data: T, message = "Success") {
  return {
    success: true,
    message,
    data,
    error: null,
    request_id: "test-req-id",
  };
}

export function httpError(
  status: number,
  message: string,
  code = `HTTP_${status}`
): AxiosError {
  const err = new AxiosError(message, code);
  err.response = {
    status,
    statusText: message,
    headers: {},
    config: {} as InternalAxiosRequestConfig,
    data: {
      success: false,
      message,
      data: null,
      error: { code, details: [] },
      request_id: "test-req-id",
    },
  };
  return err;
}

export function timeoutError(): AxiosError {
  return new AxiosError("timeout of 75000ms exceeded", "ECONNABORTED");
}

export const TEST_BOT_ID = "11111111-1111-4111-8111-111111111111";
export const MINIMAL_BOT_ID = "22222222-2222-4222-8222-222222222222";

export const testReport: IntelligenceReport = {
  ...sampleReport,
  bot_id: TEST_BOT_ID,
  transcript: {
    ...sampleReport.transcript,
    language_code: "ta-IN, hi-IN, en-IN",
  },
  minutes: {
    ...sampleReport.minutes,
    title: "Q1 Multilingual Alignment & Delivery Sync",
    meeting_date: "2026-12-15",
  },
  action_items: [
    ...sampleReport.action_items,
    {
      action_id: "ACT-002",
      title: "Confirm deployment window",
      description: "Owner and deadline remain unspecified.",
      assigned_to: null,
      deadline: null,
      priority: null,
      dependencies: [],
      status: "unknown",
      start_time: 12,
      end_time: 29,
      evidence: [],
      verification_status: "unverified",
      validation_notes: ["Unverified"],
    },
  ],
  risks: [
    ...sampleReport.risks,
    {
      risk_id: "RISK-002",
      description: "Staging credentials may miss the Friday verification window.",
      category: "deadline",
      severity: "high",
      suggested_mitigation: "Share temporary test credentials on Thursday.",
      mitigation_source: "ai_generated",
      evidence: sampleReport.risks[0].evidence,
      verification_status: "evidence_matched",
      validation_notes: [],
    },
  ],
};

export const minimalReport: IntelligenceReport = {
  ...sampleReport,
  bot_id: MINIMAL_BOT_ID,
  transcript: {
    segments: [
      {
        segment_id: "SEG-MIN-1",
        speaker: null,
        start_time: null,
        end_time: null,
        text: "Opening statement without speaker or timestamps.",
      },
    ],
    original_transcript: {},
    language_code: null,
    metadata: {},
    warnings: [],
  },
  summary: {
    objective: null,
    main_discussion_points: [],
    important_outcomes: [],
    overall_status: null,
    evidence: [],
    verification_status: "unverified",
    validation_notes: [],
  },
  minutes: {
    title:
      "VeryLongUnbreakableProjectSyncTitleForMultilingualVerification_Q4_2026_Phase2_DeliveryAlignment",
    meeting_date: null,
    duration_seconds: null,
    participants: [],
    agenda: [],
    discussion_topics: [],
    decisions: [],
    action_items: [],
    next_steps: [],
    evidence: [],
    verification_status: "unverified",
    validation_notes: [],
  },
  requirements: [],
  action_items: [],
  decisions: [],
  decision_proposals: [],
  risks: [],
  commitments: [],
  unanswered_questions: [],
  ambiguities: [],
  follow_up_recommendations: [],
  conflicts: [],
  warnings: [],
};

export const testAnswer: RagAnswer = {
  answer:
    "Excel export was confirmed for release 1.\nStaging access approval is still open.",
  status: "answered",
  verification_status: "citation_matched",
  citations: [
    {
      chunk_id: "chunk-1",
      meeting_id: TEST_BOT_ID,
      bot_id: TEST_BOT_ID,
      meeting_title: testReport.minutes.title,
      meeting_date: "2026-12-15",
      speaker: "Speaker 1",
      start_time: 81,
      end_time: 96,
      segment_ids: ["SEG-003"],
      evidence: sampleReport.transcript.segments[2].text,
      source_type: "decision",
    },
  ],
  claims: [],
  warnings: [],
  knowledge_version: "test-v1",
  metrics: { llm_api_calls: 0, answer_cache_hit: false },
};

export const testSearchResult: SearchResult = {
  results: [
    {
      chunk: {
        meeting_id: TEST_BOT_ID,
        bot_id: TEST_BOT_ID,
        organization_id: null,
        project_id: "proj-alpha",
        meeting_title: testReport.minutes.title,
        meeting_date: "2026-12-15",
        language: "ta-IN, hi-IN, en-IN",
        chunk_id: "chunk-ta-1",
        source_type: "requirement",
        source_item_id: "REQ-002",
        content: sampleReport.transcript.segments[4].text,
        content_hash: "h1",
        speakers: ["Speaker 2"],
        start_time: 187,
        end_time: 208,
        segment_ids: ["SEG-005"],
        evidence: [
          {
            segment_id: "SEG-005",
            quote: sampleReport.transcript.segments[4].text,
            speaker: "Speaker 2",
            start_time: 187,
            end_time: 208,
          },
        ],
        confirmation_status: "proposed",
        verification_status: "evidence_matched",
      },
      semantic_score: 0.91,
      keyword_score: 0.77,
      rrf_score: 0.03,
    },
  ],
  knowledge_version: "test-v1",
  metrics: { llm_api_calls: 0 },
  warnings: [],
};

export function setupStrictMockApi(
  customHandlers: Record<string, MockHandler> = {}
) {
  const calls: RecordedCall[] = [];

  const defaultHandlers: Record<string, MockHandler> = {
    "GET /health": () =>
      envelope({ status: "ok", service: "Z-Meet Test API", version: "0.1.0" }),
    "GET /meeting-rag/health": () =>
      envelope({
        mode: "single_user_local_development",
        gemini_configured: true,
        embedding_model: "gemini-embedding-001",
        embedding_dimension: 768,
        qdrant_configured: true,
        collection: "zmeet_meeting_knowledge",
        keyword_backend: "sqlite_fts5_bm25",
      }),
    "GET /meeting-rag/meetings?offset=0&limit=100": () =>
      envelope({
        meetings: [
          {
            metadata: {
              meeting_id: TEST_BOT_ID,
              bot_id: TEST_BOT_ID,
              organization_id: null,
              project_id: "proj-alpha",
              meeting_title: testReport.minutes.title,
              meeting_date: "2026-12-15",
              language: "ta-IN, hi-IN, en-IN",
            },
            revision: "r1",
            indexed_chunks: 6,
            indexed_at: 1765790000,
          },
          {
            metadata: {
              meeting_id: MINIMAL_BOT_ID,
              bot_id: MINIMAL_BOT_ID,
              organization_id: null,
              project_id: null,
              meeting_title: minimalReport.minutes.title,
              meeting_date: null,
              language: null,
            },
            revision: "r1",
            indexed_chunks: 1,
            indexed_at: 1765780000,
          },
        ],
        next_offset: null,
      }),
    [`GET /meeting-bot/${TEST_BOT_ID}/processing`]: () => { throw httpError(404, "Automatic processing not enabled"); },
    [`GET /meeting-bot/${MINIMAL_BOT_ID}/processing`]: () => { throw httpError(404, "Automatic processing not enabled"); },
    [`GET /meeting-bot/${TEST_BOT_ID}/transcript`]: () => envelope(testReport.transcript),
    [`GET /meeting-bot/${MINIMAL_BOT_ID}/transcript`]: () => envelope(minimalReport.transcript),
    [`GET /meeting-intelligence/${TEST_BOT_ID}`]: () => envelope(testReport),
    [`GET /meeting-intelligence/${TEST_BOT_ID}/status`]: () =>
      envelope({
        bot_id: TEST_BOT_ID,
        status: "completed",
        updated_at: "2026-12-15T10:00:00Z",
        error: null,
      }),
    [`GET /meeting-rag/${TEST_BOT_ID}/index-status`]: () =>
      envelope({
        bot_id: TEST_BOT_ID,
        status: "completed",
        indexed_chunks: 6,
        metrics: { total_seconds: 1.5 },
        warnings: [],
        updated_at: "2026-12-15T10:00:00Z",
        error: null,
      }),
    [`GET /meeting-intelligence/${MINIMAL_BOT_ID}`]: () =>
      envelope(minimalReport),
    [`GET /meeting-intelligence/${MINIMAL_BOT_ID}/status`]: () =>
      envelope({
        bot_id: MINIMAL_BOT_ID,
        status: "completed",
        updated_at: "2026-12-15T10:00:00Z",
        error: null,
      }),
    [`GET /meeting-rag/${MINIMAL_BOT_ID}/index-status`]: () =>
      envelope({
        bot_id: MINIMAL_BOT_ID,
        status: "completed",
        indexed_chunks: 1,
        metrics: { total_seconds: 0.4 },
        warnings: [],
        updated_at: "2026-12-15T10:00:00Z",
        error: null,
      }),
    ...customHandlers,
  };

  vi.stubGlobal("fetch", (...args: unknown[]) => {
    const url = String(args[0]);
    throw new Error(`Blocked unexpected fetch request in tests: ${url}`);
  });

  api.defaults.adapter = async config => {
    const method = (config.method || "get").toUpperCase();
    const url = config.url || "";
    let body: unknown = config.data;
    if (typeof body === "string") {
      try {
        body = JSON.parse(body);
      } catch {
        /* Keep raw string. */
      }
    }
    calls.push({ method, url, data: body });

    const key = `${method} ${url}`;
    const handler = defaultHandlers[key];
    if (!handler) {
      throw new Error(`Blocked unexpected API request in tests: ${key}`);
    }
    const payload = await handler(config, body);
    const response: AxiosResponse = {
      data: payload,
      status: 200,
      statusText: "OK",
      headers: {},
      config,
    };
    return response;
  };

  return {
    calls,
    mutationCalls: () => calls.filter(c => c.method !== "GET"),
    sampleBotId,
  };
}

export function renderRoute(initialEntry = "/") {
  const memoryRouter = createMemoryRouter(routes, {
    initialEntries: [initialEntry],
  });
  return {
    ...render(
      <ThemeProvider>
        <ToastProvider>
          <RouterProvider router={memoryRouter} />
        </ToastProvider>
      </ThemeProvider>
    ),
    router: memoryRouter,
  };
}
