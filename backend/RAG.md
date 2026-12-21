# Meeting RAG implementation and operation

The backend now indexes existing transcripts and available intelligence reports,
retrieves historical meeting evidence, and generates individually cited answers.
It uses your **existing local Qdrant server**, hosted Gemini embeddings, SQLite
FTS5 BM25, reciprocal rank fusion (RRF), the existing Groq service and LangGraph.
There is no frontend change, local embedding model, neural reranker or new server.

## Configuration

From `backend/`, install the updated requirements using the existing `.venv`:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

Add these values to `backend/.env`, preserving existing provider keys and settings:

```dotenv
GEMINI_API_KEY=your-google-ai-studio-key
GEMINI_EMBEDDING_MODEL=gemini-embedding-001
EMBEDDING_DIMENSION=768
QDRANT_URL=http://localhost:6333
QDRANT_API_KEY=
QDRANT_COLLECTION=zmeet_meeting_knowledge
```

The Qdrant URL should match your already running server. An API key is optional for
an unauthenticated loopback server; retain your key if your server requires one.
No Docker installation or server startup is performed by the application. Remote
Qdrant Cloud remains optional and requires its HTTPS endpoint and API key. HTTP is
accepted only for loopback addresses such as `localhost`, `127.0.0.1` and `::1`.

Create a Gemini API key in [Google AI Studio](https://aistudio.google.com/apikey)
and enable the API/quota appropriate to your account. Google currently documents
`gemini-embedding-001` as available with a 2,048-token input limit and flexible
128–3,072 dimensions, including the configured 768 dimensions. The adapter
normalizes returned vectors, as required for this model's smaller dimensions.
[Model reference](https://ai.google.dev/gemini-api/docs/models/gemini-embedding-001),
[normalization guidance](https://ai.google.dev/gemini-api/docs/embeddings#quality-for-smaller-dimensions).

The official `google-genai` SDK is used asynchronously with retrieval document/query
task types and explicit output dimensionality. The installed versions are
`google-genai 2.34.0` and `qdrant-client 1.20.1`; the code uses the current
`AsyncQdrantClient.query_points` API. SDK signatures were inspected locally, and
provider interactions were mocked. Account/region availability has not been checked
through a live request. A model-unavailable response is reported as an error; the
application never switches to another embedding model automatically.
[Google SDK](https://googleapis.github.io/python-genai/),
[Qdrant client](https://github.com/qdrant/qdrant-client).

Restart the backend after editing `.env`:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Keep the existing `GROQ_API_KEY` and `GROQ_MODEL`. The default model remains
`openai/gpt-oss-20b`; an existing explicit model selection is preserved. Gemini
handles embeddings, Groq handles answers, and Qdrant stores vectors locally.

## Architecture

Indexing reads stored data, never re-runs Sarvam or regenerates intelligence:

```mermaid
flowchart TD
    A[Existing transcript and optional report] --> B[Validate source and trusted scope]
    B --> C[Enrich explicit metadata and build deterministic chunks]
    C --> D{Source content unchanged?}
    D -->|Yes| E[Reuse completed index]
    D -->|No or force| F[Validate Qdrant collection]
    F --> G[Read embedding cache]
    G --> H[Gemini batches for missing embeddings only]
    H --> I[Upsert staged Qdrant revision]
    I --> J[Atomically activate local manifest, source evidence and BM25]
    J --> K[Remove stale Qdrant revisions]
```

Question answering is a separate typed LangGraph workflow:

```mermaid
flowchart TD
    A[Validate scope and normalize question/filters] --> B{Answer cache hit?}
    B -->|Yes| C[Return authorized cached answer]
    B -->|No| D{Retrieval cache hit?}
    D -->|Yes| H[Bounded context construction]
    D -->|No| E[Cached or hosted query embedding]
    D -->|No| F[Scoped SQLite BM25]
    E --> G[Scoped Qdrant semantic search]
    G --> R[Reciprocal rank fusion and deduplication]
    F --> R
    R --> H
    H --> I{Evidence sufficient?}
    I -->|No| J[Return insufficient evidence]
    I -->|Yes| K[One Groq generation attempt]
    K --> L[Validate claims and citations against source segments]
    L --> M[Remove invalid claims and cache result]
```

Parallel retrieval writes separate state fields. Metrics and warnings have explicit
append reducers. Cache and insufficient-evidence branches terminate without Groq.
Search mode uses the retrieval graph and never enters answer generation.

## API

All endpoints use the existing `{success, message, data, error, request_id}` envelope
and are registered in `/docs`. The base path is `/api/v1/meeting-rag`.

| Method | Path | Behavior |
| --- | --- | --- |
| POST | `/{bot_id}/index` | Queue existing source indexing; 202 for new/active work, 200 for unchanged completed knowledge. Optional body: `{"force": true}`. |
| GET | `/{bot_id}/index-status` | Pending/processing/completed/failed status, chunk count, metrics, safe errors and warnings. |
| POST | `/ask` | Retrieve evidence and return a cited answer or `insufficient_evidence`. |
| POST | `/search` | Return relevant chunks, evidence, channel scores and RRF scores without Groq. |
| GET | `/meetings` | Paginated indexed metadata; query parameters `offset`, `limit`, optional `project_id`. |
| DELETE | `/{bot_id}/index` | Delete that authorized meeting's RAG vectors, local chunks/evidence and related caches. Preserve source transcript and intelligence report. |
| GET | `/health` | Local configuration status only; no embedding, LLM or Qdrant request. |

Index an existing completed transcript:

```powershell
$botId = '0c205d4e-f47f-42a7-ba2d-b1f33436bcf9'
$ragUrl = 'http://127.0.0.1:8000/api/v1/meeting-rag'
Invoke-RestMethod -Method Post "$ragUrl/$botId/index"
Invoke-RestMethod "$ragUrl/$botId/index-status"
```

Ask only after indexing completes:

```powershell
$body = @{
    question = 'What did the participants say about the deadline?'
    filters = @{ bot_ids = @($botId) }
    answer_language = 'en'
} | ConvertTo-Json -Depth 5
Invoke-RestMethod -Method Post "$ragUrl/ask" -ContentType 'application/json' -Body $body
```

Calling these endpoints can consume provider quota. These commands are usage
examples and were not run against live providers during implementation.

Request filters support `organization_id`, `project_id`, `meeting_ids`, `bot_ids`,
`date_from`, `date_to`, `speakers`, `language`, `source_types`, `requirement_id`,
`action_item_id` and `latest_meeting`. Questions are limited to 2,000 UTF-8 bytes;
RAG write/request bodies are capped at 64 KiB, including streamed bodies. Result
limits and list lengths are bounded. UUID, date and enum fields are validated.

Deterministic rules handle explicit REQ/ACT IDs, generic `Speaker N` labels, "last
week" and "latest/last meeting" (including selected Tamil/Hindi equivalents).
Last week means the previous Monday–Sunday in the server's local date. Explicit
filters take precedence. Latest means the latest known meeting date: tied meetings
are retained together, and missing dates never acquire invented chronology. Project
names are not guessed from natural language; use explicit project filters.

## Sources, chunks and evidence

The existing repositories locate both bot-addressable transcript JSON and the
legacy Sarvam `<job-uuid>/<bot-uuid>.flac.json` layout. The existing normalizer
preserves original JSON, segment IDs, speaker labels and nullable timestamps.
The actual local 18-segment, two-speaker `ta-IN` transcript was exercised locally.

Transcript chunks group consecutive statements within a size budget and break at
large timestamp gaps. Whole preceding statements overlap where they fit. Oversized
turns are excerpted without rewriting text; excerpts retain the original segment ID
and whole-turn timestamps, never interpolated times. Chunk IDs also include source
position so repeated phrases are not accidentally collapsed. Different meetings
cannot share a chunk ID.

Structured requirements, actions, decisions, proposals, risks, commitments,
questions, ambiguities and summaries are separate logical units where they fit.
Only existing `evidence_matched` items with quotes matching the current transcript
are indexed. Unverified or stale report items are skipped. Proposals retain their
separate source type and confirmation status. No report is created merely to index.

Metadata comes only from explicit stored `meeting_metadata` and normalized language.
Absent project/organization/title/date remain absent. The bot UUID provides the
meeting key when no explicit meeting ID exists. Speaker labels are never mapped to
real names by guesswork.

Budgets reuse the project's conservative UTF-8-byte upper bound for byte-based BPE
tokens. This avoids a downloaded tokenizer and protects multilingual input limits,
but produces smaller chunks than exact tokenization would. These bounds are not
reported as measured provider tokens. Returned vectors must have the requested
dimension, finite entries and nonzero norm before normalization/storage.

Citation validation requires an active authorized chunk, valid meeting metadata,
visible original quote, source segment IDs, matching speaker and original timestamps.
Every answer claim needs valid citations; a claim with any invalid citation is
removed without a repair call. `verification_status=citation_matched` means source
provenance passed. It does **not** prove that a model's paraphrase logically follows
from the quote; human review remains necessary for important conclusions.

The generator is instructed to separate proposals from confirmed decisions, retain
historical dates/deadlines, cite both sides of conflicts, preserve original evidence
language and avoid guessed completion status. No extra LLM call classifies intent,
extracts filters, chunks text, reranks results or repairs citations. Transcript and
retrieved content are explicitly untrusted data, and no external-action tools are
available to the answering model. Mock tests do not establish real prompt-injection
resilience or multilingual answer accuracy.

## Storage, caching and recovery

`data/rag/knowledge.sqlite3` stores active manifests, chunks, canonical source
segments, jobs, embeddings, caches and the FTS5 index. SQLite uses WAL transactions
and short-lived explicitly closed connections. No corpus-sized neural or Python
BM25 model is loaded. Unicode tokenization preserves Indic combining marks and
technical identifiers; encoded FTS terms retain complete Tamil/Hindi tokens.

| Cache | Identity and behavior |
| --- | --- |
| Document embedding | Trusted scope partition + content + model + dimensions + document task. Shared unchanged text can reuse vectors; owner associations support deletion. |
| Query embedding | Trusted scope partition + normalized question + model + dimensions + query task. Reused across filters within the same authorized scope. |
| Retrieval | Normalized question + trusted scope + filters + active knowledge version + embedding/retrieval configuration. |
| Answer | Retrieval identity + Groq model + prompt version + answer language + context/output limits. |

Embedding cache expiration is configurable. Unchanged completed source indexes skip
embedding and Qdrant calls entirely; forced reindexing reuses unexpired embeddings.
Source/model/dimension/chunking changes produce a new manifest revision. Scoped
version hashes invalidate affected answer/retrieval keys while preserving unrelated
projects' valid caches. TTL expires old entries. Meeting deletion purges caches
containing that meeting and query-vector caches; embeddings still owned by other
meetings are retained. Concurrent identical requests share a request lock and reuse
the first completed result.

On reindex, vectors are staged under deterministic revision-specific point IDs.
Only after every batch succeeds does one SQLite transaction publish the new
manifest, BM25 rows and source evidence. Semantic searches are restricted to
published manifest keys and are rehydrated from authoritative local records.
Partial revisions are hidden, prior complete knowledge remains usable, and cached
embeddings survive retries. After publication, stale Qdrant revisions are removed.
An updated revision re-upserts its cached vectors for atomic publication; this
reduces embedding charges but is not a minimal-write cloud synchronization protocol.

Use one Uvicorn worker. The shared local job-queue utility owns tasks and cancels
them on shutdown. Indexing runs one meeting at a time, with at most four active/
queued jobs; embeddings are batched rather than retaining an entire vector matrix.
Interrupted jobs become failed on restart, without automatic replay or provider
calls. Explicit resubmission resumes reusable cached work. `force=true` supports
controlled synchronization/cleanup even when source content is unchanged.

Deletion hides the local manifest before remote deletion. If the server is
unavailable, the knowledge stays hidden and deletion can be retried. The API does
not claim successful deletion until Qdrant and local indexed records are removed.
An opt-in `RAG_AUTO_INDEX_ENABLED=true` queues indexing after intelligence is
successfully persisted. Enqueue failures cannot invalidate a completed report.

## Configuration reference

Existing Groq/Sarvam settings are preserved. New defaults live in `Settings` and
`.env.example`; paths resolve relative to `backend/`.

| Setting | Default |
| --- | --- |
| `GEMINI_API_KEY` | Empty; required for uncached hosted embeddings. |
| `GEMINI_EMBEDDING_MODEL` | `gemini-embedding-001` |
| `EMBEDDING_DIMENSION` | 768 |
| `EMBEDDING_BATCH_SIZE` | 16 |
| `EMBEDDING_TIMEOUT` / `EMBEDDING_MAX_RETRIES` | 60 seconds / 2 |
| `QDRANT_URL` | Set to your existing server; example `http://localhost:6333`. |
| `QDRANT_API_KEY` | Optional for unauthenticated loopback; required for Cloud. |
| `QDRANT_COLLECTION` | `zmeet_meeting_knowledge` |
| `RAG_STORAGE_DIR` | `data/rag` |
| `RAG_CHUNK_SIZE_TOKENS` / `RAG_CHUNK_OVERLAP_TOKENS` | 400 / 60 conservative units |
| `RAG_VECTOR_TOP_K` / `RAG_KEYWORD_TOP_K` / `RAG_CONTEXT_TOP_K` | 15 / 15 / 5 |
| `RAG_RRF_K` | 60 |
| `RAG_MAX_CONTEXT_TOKENS` | 4000 conservative units |
| `RAG_MIN_COSINE_SIMILARITY` | 0.35; a starting value needing real retrieval calibration. |
| `RAG_CACHE_ENABLED` | true; answer/retrieval/query caches. Document cache still avoids unchanged re-embedding. |
| `RAG_CACHE_TTL_SECONDS` | 3600 |
| `RAG_EMBEDDING_CACHE_TTL_SECONDS` | 2592000 |
| `RAG_ANSWER_LANGUAGE` | `en` |
| `RAG_ANSWER_MAX_OUTPUT_TOKENS` | 1500 |
| `RAG_NEURAL_RERANKER_ENABLED` | false; enabling it is rejected. |
| `RAG_AUTO_INDEX_ENABLED` | false |
| `RAG_JOB_TIMEOUT` | 1800 seconds |
| `RAG_LOCAL_ORGANIZATION_ID` | Empty/unrestricted single-user organization filter. |
| `RAG_LOCAL_PROJECT_IDS` | `[]`; optional server-owned development project restriction. |

Use a dedicated collection with unnamed 768-dimensional Cosine vectors. The
adapter creates a missing collection during indexing and validates existing vector
dimensions/distance before paid document embeddings. It creates frequently used
keyword payload indexes. A mismatched collection is neither deleted nor recreated;
choose a different collection explicitly or resolve its configuration yourself.

## Access, privacy and retrieval limits

There is no existing authentication layer. Default operation is **single-user local
development**, with the API bound to loopback. Request organization/project filters
restrict retrieval but never grant access. Server-created `AccessScope` restricts
both channels, cached responses, status and deletion. Production RAG endpoints deny
requests unless trusted authentication middleware supplies `request.state.rag_access_scope`.
This hook is not an implemented authentication/authorization system.

Manual indexing sends selected stored content to Gemini and stores it in your
configured Qdrant server. Answering sends retrieved evidence to Groq. Enable these
operations and optional automatic indexing only for meeting content you are
authorized to process with those providers. Keys use `SecretStr`; application logs
avoid full questions, transcripts, provider response bodies and credentials.
`backend/data/` is ignored by Git. This is logical indexed-knowledge deletion; raw
source files, backups and database free-space retention require a separate retention
policy if forensic deletion is needed.

BM25 has no Tamil/Hindi stemming or Tanglish transliteration normalization. Spelling
and morphology variants depend on hosted semantic retrieval. SQLite BM25 uses global
corpus statistics even though permitted records are filtered before ranking/limit;
production tenant isolation should use separate indexes or a scoped persistent
sparse-retrieval backend. RRF combines ranks using `sum(1/(k+rank))`; its scores
are never compared to cosine thresholds. Original channel scores remain available.

No live multilingual relevance, conflict resolution, hallucination resistance,
throughput or memory benchmark is claimed. For larger corpora, migrate lexical
retrieval to a persistent sparse-search service/Qdrant sparse index, add real
authentication/ACLs, durable multi-worker jobs, cross-process request coordination,
source-change notifications and operational retention/backup controls.

## Files and verification report

New implementation files:

| Files under `app/` | Responsibility |
| --- | --- |
| `embeddings/__init__.py`, `embeddings/gemini_embedding_service.py` | Hosted embedding client, batches, normalization, dimension validation, retries and caches. |
| `rag/metadata.py`, `schemas/meeting_rag.py` | Trusted scope, explicit metadata, deterministic hashes and validated wire contracts. |
| `rag/chunking.py` | Transcript/structured-item chunks, stable IDs and evidence links. |
| `rag/vector_store.py` | Local/remote Qdrant collection validation, payload indexes, upserts, filtering and deletion. |
| `rag/keyword_search.py` | Unicode-preserving persistent FTS5 BM25 tokenization. |
| `rag/reciprocal_rank_fusion.py`, `rag/hybrid_retriever.py` | Parallel retrieval channels, authoritative hydration and rank fusion. |
| `rag/context_builder.py`, `rag/citation_validator.py` | Bounded context, sufficiency and deterministic provenance checks. |
| `rag/cache.py`, `repositories/rag_repository.py` | Scoped cache identities, persistent manifests, source evidence and transactions. |
| `services/local_job_queue.py`, `services/meeting_indexing_service.py` | Shared background queue, incremental indexing, recovery and deletion. |
| `services/meeting_rag_service.py` | Provider reuse, request coalescing, answer cost controls and health. |
| `workflows/rag_state.py`, `workflows/rag_workflow.py` | Typed state, reducers, conditional execution and explicit termination. |
| `prompts/meeting_rag_prompt.py` | Grounded answering and untrusted-content instructions. |
| `api/v1/endpoints/meeting_rag.py` | Seven documented API routes and trusted-scope dependency. |

New mocked tests live in `tests/rag_fakes.py`, `test_embedding_service.py`,
`test_rag_chunking.py`, `test_rag_retrieval.py`, `test_rag_citations.py`,
`test_rag_vector_store.py`, `test_rag_api.py` and `test_rag_cache_and_sources.py`.

Modified existing files: `app/core/config.py`, `app/main.py`, `app/api/v1/router.py`,
`app/services/meeting_intelligence_service.py`, `app/rag/__init__.py`,
`tests/conftest.py`, `requirements.txt`, `.env.example` and root `README.md`.
The existing `.env` received a loopback `QDRANT_URL` only because it was missing;
all API keys and existing provider model selections were preserved.

The test fixture blocks actual HTTP transports and requests. Tests use mocked
Gemini, Qdrant and Groq responses and cover the existing API, SDK contracts,
multilingual chunking, source preservation, dimensions, caches, isolation, rank
fusion, citations, partial indexing, recovery, deletion, request limits and routes.
Final offline verification: **84 tests passed in 7.32 seconds**. `pip check` returned
**No broken requirements found**. This is test-suite runtime, not a real-provider
latency or multilingual-quality benchmark.

For this RAG implementation task: **0 live Groq calls, 0 live Gemini calls,
0 live Qdrant requests/writes, 0 Sarvam calls and 0 new meeting bots**. Actual Groq
token consumption: **0**. Package downloads and public documentation reads are not
model API tests. Memory usage was not measured. Runtime response/job metrics expose
embedding/Qdrant/LLM request counts, reported tokens when available, cache hits/misses
and processing latencies; mocked counts/timings are not real-provider benchmarks.

```powershell
.\.venv\Scripts\python.exe -m pytest -q --tb=short
.\.venv\Scripts\python.exe -m pip check
```
