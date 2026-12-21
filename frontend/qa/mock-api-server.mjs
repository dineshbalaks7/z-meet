import http from "node:http";
import { randomUUID } from "node:crypto";

const port = Number(process.env.QA_API_PORT || 8011);
const host = "127.0.0.1";

const COMPLETED_BOT_ID = "11111111-1111-4111-8111-111111111111";
const MINIMAL_BOT_ID = "22222222-2222-4222-8222-222222222222";
const PROCESSING_BOT_ID = "33333333-3333-4333-8333-333333333333";

const completedSegments = [
  {
    segment_id: "seg-qa-001",
    speaker: "Speaker 1",
    start_time: 14,
    end_time: 32,
    text: "Let us finalize the Q1 onboarding checklist and confirm API handoff dates before Friday.",
  },
  {
    segment_id: "seg-qa-002",
    speaker: "Speaker 2",
    start_time: 48,
    end_time: 69,
    text: "தமிழ் மற்றும் ஆங்கிலம் இரண்டிலும் தேடல் முடிவுகள் சரியாக வர வேண்டும்.",
  },
  {
    segment_id: "seg-qa-003",
    speaker: "Speaker 1",
    start_time: 92,
    end_time: 112,
    text: "Agreed. Bilingual search accuracy is confirmed for release 1. Speaker 2 will document the test queries by Thursday.",
  },
  {
    segment_id: "seg-qa-004",
    speaker: "Speaker 3",
    start_time: 138,
    end_time: 155,
    text: "रिपोर्ट में अनसुलझे सवाल और जोखिम अलग से दिखने चाहिए ताकि फॉलो-अप आसान हो।",
  },
];

const completedReport = {
  bot_id: COMPLETED_BOT_ID,
  generated_at: "2026-12-15T09:15:00Z",
  report_language: "en",
  transcript: {
    segments: completedSegments,
    original_transcript: { qa_fixture: true },
    language_code: "ta-IN, hi-IN, en-IN",
    metadata: {
      title: "Q1 Multilingual Onboarding & Search Review",
      meeting_date: "2026-12-15",
      duration_seconds: 1840,
    },
    warnings: [],
  },
  summary: {
    objective:
      "Confirm Q1 multilingual search requirements, API handoff schedule, and report structure.",
    main_discussion_points: [
      "Bilingual search must handle Tamil and English queries accurately.",
      "Test query documentation is scheduled ahead of Friday handoff.",
      "Unresolved questions and risks require clear separation in reports.",
    ],
    important_outcomes: [
      "Bilingual search confirmed for release 1.",
      "Test query list committed by Thursday.",
    ],
    overall_status: "Confirmed for release 1 with one documentation dependency.",
    evidence: [
      {
        segment_id: "seg-qa-001",
        quote: completedSegments[0].text,
        speaker: "Speaker 1",
        start_time: 14,
        end_time: 32,
      },
    ],
    verification_status: "evidence_matched",
    validation_notes: [],
  },
  minutes: {
    title: "Q1 Multilingual Onboarding & Search Review",
    meeting_date: "2026-12-15",
    duration_seconds: 1840,
    participants: ["Speaker 1", "Speaker 2", "Speaker 3"],
    agenda: ["Release 1 scope", "Multilingual search", "Reporting risks"],
    discussion_topics: [
      "Tamil and English query retrieval",
      "Thursday test query handoff",
      "Visible risks and open questions",
    ],
    decisions: ["DEC-101"],
    action_items: ["ACT-101"],
    next_steps: ["Review test query coverage on Thursday."],
    evidence: [
      {
        segment_id: "seg-qa-003",
        quote: completedSegments[2].text,
        speaker: "Speaker 1",
        start_time: 92,
        end_time: 112,
      },
    ],
    verification_status: "evidence_matched",
    validation_notes: [],
  },
  requirements: [
    {
      requirement_id: "REQ-101",
      title: "Support bilingual Tamil and English search",
      description:
        "Search results must preserve and accurately retrieve Tamil and English segments.",
      requirement_type: "functional",
      requested_by: "Speaker 2",
      priority: "high",
      acceptance_criteria: [
        "Tamil and English queries return matching original-language segments.",
      ],
      dependencies: [],
      start_time: 48,
      end_time: 69,
      confirmation_status: "confirmed",
      evidence: [
        {
          segment_id: "seg-qa-002",
          quote: completedSegments[1].text,
          speaker: "Speaker 2",
          start_time: 48,
          end_time: 69,
        },
      ],
      verification_status: "evidence_matched",
      validation_notes: [],
    },
    {
      requirement_id: "REQ-102",
      title: "Separate unresolved questions and risks in reports",
      description:
        "Display unresolved questions and risks cleanly to simplify follow-up.",
      requirement_type: "functional",
      requested_by: "Speaker 3",
      priority: "medium",
      acceptance_criteria: [],
      dependencies: [],
      start_time: 138,
      end_time: 155,
      confirmation_status: "proposed",
      evidence: [
        {
          segment_id: "seg-qa-004",
          quote: completedSegments[3].text,
          speaker: "Speaker 3",
          start_time: 138,
          end_time: 155,
        },
      ],
      verification_status: "evidence_matched",
      validation_notes: [],
    },
  ],
  action_items: [
    {
      action_id: "ACT-101",
      title: "Document multilingual test queries",
      description: "Prepare sample Tamil and English queries for verification.",
      assigned_to: "Speaker 2",
      deadline: "Thursday",
      priority: "high",
      dependencies: [],
      status: "open",
      start_time: 92,
      end_time: 112,
      evidence: [
        {
          segment_id: "seg-qa-003",
          quote: completedSegments[2].text,
          speaker: "Speaker 1",
          start_time: 92,
          end_time: 112,
        },
      ],
      verification_status: "evidence_matched",
      validation_notes: [],
    },
    {
      action_id: "ACT-102",
      title: "Verify Friday handoff readiness",
      description: "Unassigned verification task without a stated deadline.",
      assigned_to: null,
      deadline: null,
      priority: null,
      dependencies: ["ACT-101"],
      status: "unknown",
      start_time: 14,
      end_time: 32,
      evidence: [
        {
          segment_id: "seg-qa-001",
          quote: completedSegments[0].text,
          speaker: "Speaker 1",
          start_time: 14,
          end_time: 32,
        },
      ],
      verification_status: "unverified",
      validation_notes: ["Owner not specified in transcript."],
    },
  ],
  decisions: [
    {
      decision_id: "DEC-101",
      description: "Include bilingual Tamil and English search in release 1.",
      decision_maker: "Speaker 1",
      reason: "Required for Q1 onboarding.",
      impact: "Release 1 search covers Tamil and English queries.",
      timestamp: 92,
      confirmation_status: "confirmed",
      evidence: [
        {
          segment_id: "seg-qa-003",
          quote: completedSegments[2].text,
          speaker: "Speaker 1",
          start_time: 92,
          end_time: 112,
        },
      ],
      verification_status: "evidence_matched",
      validation_notes: [],
    },
  ],
  decision_proposals: [
    {
      decision_id: "PROP-101",
      description: "Schedule weekly multilingual follow-up reviews.",
      decision_maker: null,
      reason: null,
      impact: null,
      timestamp: 138,
      confirmation_status: "proposed",
      evidence: [
        {
          segment_id: "seg-qa-004",
          quote: completedSegments[3].text,
          speaker: "Speaker 3",
          start_time: 138,
          end_time: 155,
        },
      ],
      verification_status: "evidence_matched",
      validation_notes: [],
    },
  ],
  risks: [
    {
      risk_id: "RISK-101",
      description: "Incomplete test query coverage could delay Friday handoff.",
      category: "deadline",
      severity: "high",
      suggested_mitigation:
        "Review bilingual query examples on Thursday afternoon.",
      mitigation_source: "ai_generated",
      evidence: [
        {
          segment_id: "seg-qa-003",
          quote: completedSegments[2].text,
          speaker: "Speaker 1",
          start_time: 92,
          end_time: 112,
        },
      ],
      verification_status: "evidence_matched",
      validation_notes: [],
    },
  ],
  commitments: [
    {
      commitment_id: "COM-101",
      person: "Speaker 2",
      commitment: "Document test queries by Thursday.",
      expected_completion_date: "Thursday",
      related_requirement_ids: ["REQ-101"],
      related_action_ids: ["ACT-101"],
      timestamp: 92,
      evidence: [
        {
          segment_id: "seg-qa-003",
          quote: completedSegments[2].text,
          speaker: "Speaker 1",
          start_time: 92,
          end_time: 112,
        },
      ],
      verification_status: "evidence_matched",
      validation_notes: [],
    },
  ],
  unanswered_questions: [
    {
      question_id: "Q-101",
      question: "Which fallback query language should be checked first?",
      raised_by: "Speaker 3",
      related_topic: "Search verification",
      suggested_follow_up: "Confirm priority with QA leads before Thursday.",
      follow_up_source: "ai_generated",
      evidence: [
        {
          segment_id: "seg-qa-004",
          quote: completedSegments[3].text,
          speaker: "Speaker 3",
          start_time: 138,
          end_time: 155,
        },
      ],
      verification_status: "evidence_matched",
      validation_notes: [],
    },
  ],
  ambiguities: [
    {
      ambiguity_id: "AMB-101",
      description: "Exact Thursday review time was not specified.",
      related_requirement_ids: ["REQ-101"],
      clarification_question: "What time on Thursday is the query handoff due?",
      clarification_source: "ai_generated",
      evidence: [
        {
          segment_id: "seg-qa-003",
          quote: completedSegments[2].text,
          speaker: "Speaker 1",
          start_time: 92,
          end_time: 112,
        },
      ],
      verification_status: "evidence_matched",
      validation_notes: [],
    },
  ],
  follow_up_recommendations: [
    {
      recommendation_id: "FOLLOW-101",
      recommendation:
        "Pair Speaker 2 with QA to verify Tamil and Hindi search inputs.",
      related_item_ids: ["REQ-101", "ACT-101"],
      source: "ai_generated",
    },
  ],
  conflicts: [],
  metrics: { model: "qa-mock", llm_calls: 0, input_tokens: 0, output_tokens: 0 },
  warnings: ["Local QA fixture report. Zero live model calls."],
};

const minimalReport = {
  ...completedReport,
  bot_id: MINIMAL_BOT_ID,
  transcript: {
    segments: [
      {
        segment_id: "seg-min-001",
        speaker: null,
        start_time: null,
        end_time: null,
        text: "Unattributed opening statement without date or duration metadata.",
      },
    ],
    original_transcript: { qa_fixture: true },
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
  warnings: ["Minimal metadata fixture."],
};

const indexedMeetings = [
  {
    metadata: {
      meeting_id: COMPLETED_BOT_ID,
      bot_id: COMPLETED_BOT_ID,
      organization_id: null,
      project_id: "onboarding-q1",
      meeting_title: completedReport.minutes.title,
      meeting_date: "2026-12-15",
      language: "ta-IN, hi-IN, en-IN",
    },
    revision: "qa-rev-1",
    indexed_chunks: 8,
    indexed_at: 1765790100,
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
    revision: "qa-rev-1",
    indexed_chunks: 1,
    indexed_at: 1765790000,
  },
];

const bots = new Map([
  [PROCESSING_BOT_ID, { status: "in_call_recording", audio: null, polls: 0 }],
]);
const intelJobs = new Map([
  [
    COMPLETED_BOT_ID,
    {
      bot_id: COMPLETED_BOT_ID,
      status: "completed",
      updated_at: "2026-12-15T09:15:00Z",
      error: null,
    },
  ],
  [
    MINIMAL_BOT_ID,
    {
      bot_id: MINIMAL_BOT_ID,
      status: "completed",
      updated_at: "2026-12-15T09:10:00Z",
      error: null,
    },
  ],
]);
const indexJobs = new Map([
  [
    COMPLETED_BOT_ID,
    {
      bot_id: COMPLETED_BOT_ID,
      status: "completed",
      indexed_chunks: 8,
      metrics: { total_seconds: 1.2 },
      warnings: [],
      updated_at: "2026-12-15T09:16:00Z",
      error: null,
    },
  ],
]);

const reports = new Map([
  [COMPLETED_BOT_ID, completedReport],
  [MINIMAL_BOT_ID, minimalReport],
]);

const stats = { requests: 0, byRoute: {} };

function sendJson(res, status, body) {
  res.writeHead(status, {
    "Content-Type": "application/json",
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Methods": "GET, POST, DELETE, OPTIONS",
    "Access-Control-Allow-Headers": "Accept, Content-Type",
    "X-Request-ID": randomUUID(),
  });
  res.end(JSON.stringify(body));
}

function envelope(data, message = "Success") {
  return {
    success: true,
    message,
    data,
    error: null,
    request_id: randomUUID(),
  };
}

function errorEnvelope(code, message) {
  return {
    success: false,
    message,
    data: null,
    error: { code, details: [] },
    request_id: randomUUID(),
  };
}

function readBody(req) {
  return new Promise(resolve => {
    const chunks = [];
    req.on("data", chunk => chunks.push(chunk));
    req.on("end", () => {
      try {
        resolve(JSON.parse(Buffer.concat(chunks).toString("utf8") || "{}"));
      } catch {
        resolve({});
      }
    });
  });
}

const server = http.createServer(async (req, res) => {
  if (req.method === "OPTIONS") {
    res.writeHead(204, {
      "Access-Control-Allow-Origin": "*",
      "Access-Control-Allow-Methods": "GET, POST, DELETE, OPTIONS",
      "Access-Control-Allow-Headers": "Accept, Content-Type",
    });
    res.end();
    return;
  }

  const url = new URL(req.url || "/", `http://${host}:${port}`);
  const path = url.pathname;
  stats.requests += 1;
  stats.byRoute[`${req.method} ${path}`] =
    (stats.byRoute[`${req.method} ${path}`] || 0) + 1;

  if (path === "/qa/stats") {
    return sendJson(res, 200, stats);
  }

  if (path === "/health" || path === "/api/v1/health") {
    return sendJson(
      res,
      200,
      envelope(
        { status: "ok", service: "Z-Meet QA Mock API", version: "0.1.0-qa" },
        "Service is healthy."
      )
    );
  }

  if (path === "/api/v1/meetings") {
    return sendJson(
      res,
      200,
      envelope([], "Meeting storage is not configured; returning an empty collection.")
    );
  }

  if (path === "/api/v1/meeting-rag/health") {
    return sendJson(
      res,
      200,
      envelope({
        mode: "qa_mock_local",
        gemini_configured: true,
        embedding_model: "gemini-embedding-001",
        embedding_dimension: 768,
        qdrant_configured: true,
        collection: "zmeet_meeting_knowledge",
        keyword_backend: "sqlite_fts5_bm25",
        live_provider_health_checked: false,
        auto_index_enabled: false,
      })
    );
  }

  if (path === "/api/v1/meeting-rag/meetings") {
    return sendJson(
      res,
      200,
      envelope({ meetings: indexedMeetings, next_offset: null })
    );
  }

  if (path === "/api/v1/meeting-rag/ask" && req.method === "POST") {
    const body = await readBody(req);
    const question = String(body.question || "");
    const citations = [
      {
        chunk_id: "qa-chunk-1",
        meeting_id: COMPLETED_BOT_ID,
        bot_id: COMPLETED_BOT_ID,
        meeting_title: completedReport.minutes.title,
        meeting_date: "2026-12-15",
        speaker: "Speaker 1",
        start_time: 92,
        end_time: 112,
        segment_ids: ["seg-qa-003"],
        evidence: completedSegments[2].text,
        source_type: "decision",
      },
      {
        chunk_id: "qa-chunk-2",
        meeting_id: COMPLETED_BOT_ID,
        bot_id: COMPLETED_BOT_ID,
        meeting_title: completedReport.minutes.title,
        meeting_date: "2026-12-15",
        speaker: "Speaker 2",
        start_time: 48,
        end_time: 69,
        segment_ids: ["seg-qa-002"],
        evidence: completedSegments[1].text,
        source_type: "requirement",
      },
    ];
    return sendJson(
      res,
      200,
      envelope({
        answer: `Mock QA answer for: "${question}"\n\nBilingual Tamil and English search is confirmed for release 1, and Speaker 2 committed to documenting test queries by Thursday.`,
        status: "answered",
        verification_status: "citation_matched",
        citations,
        claims: [],
        warnings: ["QA mock response. Zero live Groq or Gemini requests."],
        knowledge_version: "qa-rev-1",
        metrics: { llm_api_calls: 0, embedding_api_calls: 0, answer_cache_hit: false },
      })
    );
  }

  if (path === "/api/v1/meeting-rag/search" && req.method === "POST") {
    const body = await readBody(req);
    const q = String(body.question || "").toLowerCase();
    const hits = completedSegments
      .filter(s => !q || s.text.toLowerCase().includes(q) || q.includes("bilingual") || q.includes("tamil") || q.includes("release") || q.includes("query"))
      .map((s, idx) => ({
        chunk: {
          meeting_id: COMPLETED_BOT_ID,
          bot_id: COMPLETED_BOT_ID,
          organization_id: null,
          project_id: "onboarding-q1",
          meeting_title: completedReport.minutes.title,
          meeting_date: "2026-12-15",
          language: "ta-IN, hi-IN, en-IN",
          chunk_id: `qa-search-chunk-${idx}`,
          source_type: idx === 1 ? "requirement" : "transcript",
          source_item_id: idx === 1 ? "REQ-101" : null,
          content: s.text,
          content_hash: `hash-${idx}`,
          speakers: s.speaker ? [s.speaker] : [],
          start_time: s.start_time,
          end_time: s.end_time,
          segment_ids: [s.segment_id],
          evidence: [
            {
              segment_id: s.segment_id,
              quote: s.text,
              speaker: s.speaker,
              start_time: s.start_time,
              end_time: s.end_time,
            },
          ],
          confirmation_status: null,
          verification_status: "evidence_matched",
        },
        semantic_score: 0.89,
        keyword_score: 0.81,
        rrf_score: 0.032,
      }));
    return sendJson(
      res,
      200,
      envelope({
        results: hits,
        knowledge_version: "qa-rev-1",
        metrics: { llm_api_calls: 0, embedding_api_calls: 0 },
        warnings: ["QA mock search. Zero live provider calls."],
      })
    );
  }

  if (path === "/api/v1/meeting-bot/join" && req.method === "POST") {
    const body = await readBody(req);
    const meetingUrl = String(body.meeting_url || "");
    if (meetingUrl.includes("missing-id")) {
      return sendJson(res, 200, envelope({ accepted: true }, "Accepted"));
    }
    const id = randomUUID();
    bots.set(id, { status: "joining_call", audio: null, polls: 0 });
    return sendJson(
      res,
      200,
      envelope({ bot_id: id }, "Meeting bot requested successfully")
    );
  }

  const botMatch = path.match(/^\/api\/v1\/meeting-bot\/([^/]+)\/(status|details|transcribe|download-audio)$/);
  if (botMatch) {
    const [, botId, action] = botMatch;
    const state = bots.get(botId) || { status: "completed", audio: null, polls: 0 };
    if (action === "status") {
      if (state.status === "joining_call") state.status = "in_call_recording";
      else if (state.status === "in_call_recording" && state.polls++ > 0) {
        state.status = "completed";
      }
      bots.set(botId, state);
      return sendJson(res, 200, envelope({ status: state.status }));
    }
    if (action === "details") {
      return sendJson(res, 200, envelope({ audio: state.audio }));
    }
    if (action === "download-audio" && req.method === "POST") {
      return sendJson(res, 200, {
        success: true,
        bot_id: botId,
        filename: `${botId}.wav`,
        file_size_bytes: 1024,
        status: "downloaded",
      });
    }
    if (action === "transcribe" && req.method === "POST") {
      return sendJson(
        res,
        200,
        envelope({
          bot_id: botId,
          raw_result: {
            diarized_transcript: {
              entries: [
                {
                  speaker_id: 1,
                  start_time_seconds: 5,
                  end_time_seconds: 18,
                  transcript: "QA mocked transcription segment.",
                },
              ],
            },
          },
        })
      );
    }
  }

  const intelMatch = path.match(/^\/api\/v1\/meeting-intelligence\/([^/]+)(\/(status|generate))?$/);
  if (intelMatch) {
    const [, botId, , sub] = intelMatch;
    if (!sub && req.method === "GET") {
      const report = reports.get(botId);
      if (report) return sendJson(res, 200, envelope(report));
      const job = intelJobs.get(botId);
      if (job) {
        return sendJson(
          res,
          409,
          errorEnvelope("HTTP_409", `Intelligence report is ${job.status}`)
        );
      }
      return sendJson(
        res,
        404,
        errorEnvelope("HTTP_404", "No stored intelligence report for this bot")
      );
    }
    if (sub === "status") {
      const job = intelJobs.get(botId);
      if (!job) {
        return sendJson(
          res,
          404,
          errorEnvelope("HTTP_404", "No transcript or intelligence job for this bot")
        );
      }
      return sendJson(res, 200, envelope(job));
    }
    if (sub === "generate" && req.method === "POST") {
      const existing = intelJobs.get(botId);
      if (existing) return sendJson(res, 200, envelope(existing));
      const job = {
        bot_id: botId,
        status: "pending",
        updated_at: new Date().toISOString(),
        error: null,
      };
      intelJobs.set(botId, job);
      return sendJson(res, 202, envelope(job, "Processing accepted"));
    }
  }

  const ragMatch = path.match(/^\/api\/v1\/meeting-rag\/([^/]+)\/(index|index-status)$/);
  if (ragMatch) {
    const [, botId, sub] = ragMatch;
    if (sub === "index-status") {
      const job = indexJobs.get(botId);
      if (!job) {
        return sendJson(
          res,
          404,
          errorEnvelope("HTTP_404", "No completed transcript or indexed knowledge for this meeting")
        );
      }
      return sendJson(res, 200, envelope(job));
    }
    if (sub === "index" && req.method === "POST") {
      const job = indexJobs.get(botId) || {
        bot_id: botId,
        status: "completed",
        indexed_chunks: 4,
        metrics: { total_seconds: 0.4 },
        warnings: [],
        updated_at: new Date().toISOString(),
        error: null,
      };
      indexJobs.set(botId, job);
      return sendJson(res, 200, envelope(job));
    }
  }

  sendJson(res, 404, errorEnvelope("HTTP_404", "Endpoint not mocked"));
});

server.listen(port, host, () => {
  console.log(`Z-Meet QA Mock API listening on http://${host}:${port}/api/v1`);
});
