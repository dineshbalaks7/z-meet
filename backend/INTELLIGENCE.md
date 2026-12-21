# Meeting intelligence

Run from `E:\Z-Meet\backend` with the existing `.venv`:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Add your Groq key to `.env`. Preserve existing Meeting BaaS/Sarvam credentials.

```dotenv
GROQ_API_KEY=your-key
GROQ_MODEL=openai/gpt-oss-20b
LLM_TEMPERATURE=0
LLM_MAX_RETRIES=2
LLM_TIMEOUT=60
MEETING_REPORT_LANGUAGE=en
```

The default model supports strict JSON Schema output on Groq. The installed
`langchain-groq>=1.2.1` integration is exercised in `tests/test_groq_service.py`.
If the provider rejects native structured output as unsupported or fails native JSON generation, the
adapter switches to JSON-object mode and validates with the same Pydantic schema.
Other configurable models use this JSON fallback. Auth failures and rate limits
never trigger a format downgrade. Provider retries and validation retries are
bounded separately; SDK retries are disabled to avoid multiplying API requests.

Sources: [Groq structured outputs](https://console.groq.com/docs/structured-outputs),
[LangChain Groq structured output](https://reference.langchain.com/python/langchain-groq/chat_models/ChatGroq/with_structured_output),
[LangGraph graph API](https://docs.langchain.com/oss/python/langgraph/graph-api).

## Generate and retrieve

Use a bot UUID whose Sarvam Batch transcript has completed. Generation reads the
existing local transcript; it does not join a bot, download audio or repeat STT.

```powershell
$botId = '0c205d4e-f47f-42a7-ba2d-b1f33436bcf9'
$baseUrl = "http://127.0.0.1:8000/api/v1/meeting-intelligence/$botId"
Invoke-RestMethod -Method Post "$baseUrl/generate"
Invoke-RestMethod "$baseUrl/status"
# After status becomes completed:
Invoke-RestMethod $baseUrl
Invoke-RestMethod "$baseUrl/summary"
Invoke-RestMethod "$baseUrl/requirements"
Invoke-RestMethod "$baseUrl/action-items"
Invoke-RestMethod "$baseUrl/decisions"
Invoke-RestMethod "$baseUrl/risks"
```

Responses use the existing `{success, message, data, error, request_id}` envelope.

| Request | Behavior |
| --- | --- |
| `POST /{bot_id}/generate` | 202 for new/active jobs; completed reports reuse their stored result with 200. Returns a job and a `Location` status URL. |
| `GET /{bot_id}/status` | `pending`, `processing`, `completed` or `failed`, with a safe error on failure. A valid transcript without a submitted job is pending. |
| `GET /{bot_id}` | Full persisted JSON report, including original transcript, normalized segments, metrics and warnings. |
| `GET /{bot_id}/summary` | Stored executive summary. |
| `GET /{bot_id}/requirements` | Stored requirements with confirmation states. |
| `GET /{bot_id}/action-items` | Stored tasks, nullable owners/deadlines and evidence. |
| `GET /{bot_id}/decisions` | Confirmed decisions; proposals remain in the full report's `decision_proposals`. |
| `GET /{bot_id}/risks` | Stored risks/blockers with mitigation source labels. |

All paths above have prefix `/api/v1/meeting-intelligence`. All GET requests read
local files without an LLM call. Missing transcripts/reports return 404. Invalid or
incomplete transcripts and reports still processing return 409. Missing Groq
configuration returns 503. A full local queue returns 429. Failed jobs can be
resubmitted; completed jobs are deliberately cached (there is no force/regenerate
endpoint). Preserve reports you need before manually clearing their bot directory.

## Storage and the existing Sarvam output

The parser was built against the actual saved Tamil Batch JSON:

```text
data/transcripts/<batch-job-uuid>/<bot-uuid>.flac.json
diarized_transcript.entries[]
  transcript
  speaker_id
  start_time_seconds
  end_time_seconds
```

It supports that legacy layout and the existing service's `raw_result` wrapper.
New meeting transcriptions also save a bot-addressable copy at
`data/transcripts/<bot-uuid>.json`; the Batch originals and existing HTTP response
are preserved. If several legacy outputs match a bot, the most recent is used.
Plain `transcript` text is a fallback with null speakers/timestamps. Invalid times
are omitted with warnings. Empty entries are removed. Segment IDs are deterministic
hashes of source position, speaker, timestamps and text.

Reports and job status are atomically written to:

```text
data/intelligence/<bot-uuid>/report.json
data/intelligence/<bot-uuid>/status.json
```

The original JSON is included losslessly in the stored report. Speaker IDs remain
`Speaker 0`, `Speaker 1`, etc.; they are not guessed participant names. Optional
explicit `meeting_metadata` may supply `title`, `meeting_date`, `duration_seconds`
and `participants`. Missing title/date/duration stay null. Duration is not inferred
from incomplete transcript coverage. Relative deadlines remain as spoken.

## Workflow and evidence

```text
load existing transcript → validate/preprocess → check length/chunk
  → grouped extraction per chunk (bounded parallel map)
  → exact evidence validation → semantic audit
  → merge latest chunk attempts → conditional quality check
      ↳ retry only failed sections, up to INTELLIGENCE_QUALITY_RETRIES
  → deduplicate/reconcile → synthesize and revalidate narrative
  → assemble final report → persist → end
```

Short transcripts use one grouped extraction plus one audit, with no per-feature
agent calls. Long transcripts use the same grouped extraction in parallel, with
stable segment IDs and overlapping full speaker turns. Unusually long turns are
excerpted without rewriting text; excerpts retain the original ID, speaker and
whole-turn timestamps rather than fabricated sub-turn times. The full original
turn stays in the normalized transcript.

Input budgets use a conservative **UTF-8 byte upper bound** for byte-based BPE
tokens, including schema/prompt overhead and reserved output. This intentionally
overestimates tokens for multilingual speech, needs no tokenizer download, and may
produce more chunks than an exact tokenizer. Actual provider input/output tokens
are recorded separately. Never describe these estimates as exact token counts.

Narrative synthesis uses bounded hierarchical reduction. Cross-chunk reconciliation
merges compatible semantic duplicates, preserves incompatible tasks/requirements,
and flags potential conflicts for review. When records exceed one context window,
bounded batches and packed similar-record comparisons are used; semantic matching
can still miss paraphrases. Open questions/ambiguities are checked against every
transcript chunk together in bounded groups; a later answer requires exact source
evidence before an open item is removed.

Every extracted factual item must have matching segment IDs and original-language
quotes. Source speakers/timestamps are checked; item times are derived from source
segments. Invented owners/deadlines are cleared. A separate model audit checks
semantic entailment, assignments, confirmation/proposals, priorities, criteria,
dependencies and metadata. Claims absent from the audit or rejected by it are
removed, as are invalid evidence references. Remaining optional unsupported fields
are cleared or marked unverified. No LLM confidence score is accepted as evidence.
`evidence_matched` means provenance and the semantic audit passed; it is not a
guarantee of truth. Review important business decisions against the quoted source.

Summary/minutes and all other report fields use `MEETING_REPORT_LANGUAGE` (English
by default). Evidence is never translated. Mitigations distinguish `meeting` from
`ai_generated`; recommendations and clarification questions are labelled
`ai_generated`. Provider prompts treat transcript text as untrusted data. No tools
or autonomous agent loops are exposed to transcript instructions.

## Configuration and operation

| Setting | Default / purpose |
| --- | --- |
| `SARVAM_BATCH_OUTPUT_DIR` | `data/transcripts`; shared existing Batch output root. |
| `INTELLIGENCE_STORAGE_DIR` | `data/intelligence`; local reports/status. |
| `INTELLIGENCE_CHUNK_TOKENS` | 800 GPT-OSS tokens per chunk; reduced further if the complete request would exceed the account budget. |
| `INTELLIGENCE_OVERLAP_TOKENS` | 60; whole preceding turns that fit this budget. |
| `INTELLIGENCE_CONCURRENCY` | 1 simultaneous LLM request within one report. |
| `INTELLIGENCE_QUALITY_RETRIES` | 1 retry round for failed sections. |
| `INTELLIGENCE_JOB_TIMEOUT` | 1800 seconds for a running report. |
| `LLM_MAX_OUTPUT_TOKENS` | 4096, including model reasoning tokens. |
| `LLM_CONTEXT_TOKENS` | 131072; change to match any replacement model. |
| `LLM_REQUEST_TOKEN_LIMIT` | 8000 total estimated tokens, including prompt, schema, source, output allowance and safety margin. Set at or below your account limit. |
| `LLM_REASONING_EFFORT` | `low` in the local environment, to preserve the report output allowance. |
| `LLM_MAX_RETRIES` | 2 transport/output retries per call; rate-limit Retry-After is honored up to 120 seconds. Oversized requests are not retried. |
| `LLM_TIMEOUT` | 60 seconds per model attempt. |
| `INTELLIGENCE_CALL_CACHE_ENABLED` | True; reuse validated completed report steps after a later stage fails. |

The model context window and the account token limit are separate settings. Strict
output schemas keep shared definitions instead of repeating them in every section.
Extraction, review, synthesis and reconciliation use the account budget, and the
adapter rejects oversized payloads locally before making a paid call.

Provider schemas use the documented structural subset: literal constants become
single-value enums, server-owned verification fields are filled locally, and field
constraints such as quote length remain enforced by Pydantic after generation.
HTTP 400 responses stop identical retries and cancel further queued requests for
the same report configuration. A schema-specific rejection can use one JSON-object
fallback; error logs contain only safe codes, parameter names and categories.

Report-generation responses cite short evidence references instead of repeating
quotes, speaker labels and timestamps in every finding. The server restores the
exact original evidence and retains the existing provenance and semantic checks.
Meeting metadata, derived timestamps and generated item IDs are filled locally.
Synthesis uses already verified notes and is re-audited against stored evidence.

Successful, schema-validated report steps are cached privately under
`data/intelligence/.llm-cache/`. Cache identity includes model, settings, schema,
prompt and source payload. Partial, truncated and invalid responses are never
cached. Report usage metrics count new calls in the current attempt and report
`llm_cache_hits` separately. Completion logs show safe finish reasons and token
counts so an HTTP 200 with a truncated response is distinguishable from success.

The local GPT-OSS tokenizer is cached in `backend/data/tokenizers/`. For a fresh
installation, run this once from `backend/` after installing dependencies:

```powershell
.venv\Scripts\python.exe -m app.llm.token_budget
```

This downloads public tokenizer data only. Requests never download it themselves;
if it is unavailable, conservative UTF-8 byte counting is used instead.

Paths resolve relative to `backend/`. Use **one Uvicorn worker** for this local
in-process queue. One report runs at a time, with up to 16 accepted active/queued
jobs. Background tasks are held by the app and canceled cleanly on shutdown.
Interrupted pending/processing jobs become failed on restart and can be resubmitted;
they are not automatically replayed. Atomic files and per-bot lock files prevent
duplicate submissions in this deployment. Multiple API workers/hosts need an
external queue and coordination, which this local implementation does not provide.

Metrics include actual token usage when returned, aggregate LLM duration (which can
exceed wall time under parallelism), total duration, LLM call/retry counts, chunks,
quality retry rounds and validation removals across all attempts. Provider response
bodies, prompts and credentials are not included in job errors or workflow logs.
Report/transcript files contain meeting content; `.gitignore` excludes `backend/data/`.

The frontend intelligence screens are still placeholders; this feature is exposed
through the backend API and `/docs`.

## Verification

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m pip check
```

Offline tests cover the existing API, multilingual preprocessing, missing data,
long turns/overlap, fabricated evidence, owners/deadlines, semantic rejection,
proposal separation, selective graph retries, parallel map reduction, later answers,
background idempotency/failure, stored retrieval, CORS and the actual installed
LangChain/Groq serializer including native/fallback JSON, usage, timeouts and 429s.
