# Z-Meet — AI Meeting Intelligence Assistant

Z-Meet is the foundation for converting multilingual business meeting recordings into transcripts, meeting minutes, requirements, action items, decisions, risks, and searchable organisational knowledge.

For intelligence setup, endpoints, evidence checks and local job operation, see [backend/INTELLIGENCE.md](backend/INTELLIGENCE.md).

For hosted Gemini embeddings, local Qdrant, hybrid meeting search and cited answers, see [backend/RAG.md](backend/RAG.md).

The frontend and backend run independently. The frontend provides the public landing page, fictional sample report, workspace shell, meeting processing workflow, structured meeting intelligence reports, transcript viewer, evidence panels, historical search, and RAG chat assistant. The backend supports Meeting BaaS bots, recording retrieval, Sarvam transcription, a Groq/LangGraph intelligence workflow, and multilingual historical meeting RAG with hosted Gemini embeddings, local Qdrant or Qdrant Cloud, and disk-backed BM25. Authentication, authorisation infrastructure and production job infrastructure remain future work. This is a single-user local development application.

## Deployment

For the Vercel frontend and Render backend setup, see [DEPLOYMENT.md](DEPLOYMENT.md).
It includes native Python hosting, persistent storage, self-hosted Qdrant on Render, provider settings,
and the exact API URL and CORS values to configure.

## Prerequisites

- Node.js 22.12+ and npm (Node.js 24 LTS recommended).
- Python 3.11+ with pip and venv.
- Health and stored-result retrieval work without provider keys. Bot joining requires Meeting BaaS, transcription requires Sarvam, and intelligence generation requires Groq. RAG uses hosted Gemini embeddings and your existing local Qdrant server. No new server or Docker setup is required.

## Quick start — Windows PowerShell

Run each application in its own terminal. These commands use the virtual environment's Python directly, so PowerShell script activation is unnecessary. `npm.cmd` also avoids PowerShell execution-policy restrictions on `npm.ps1`.

Backend installation, from the repository root:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
```

Backend startup, from `backend/`:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Frontend installation, from the repository root in another terminal:

```powershell
cd frontend
if (!(Test-Path .env)) { Copy-Item .env.example .env }
npm.cmd ci
```

Frontend startup, from `frontend/`:

```powershell
npm.cmd run dev
```

- Application: <http://127.0.0.1:5000>
- Health: <http://127.0.0.1:8000/api/v1/health>
- API documentation: <http://127.0.0.1:8000/docs>
- OpenAPI specification: <http://127.0.0.1:8000/openapi.json>

Copy the example environment files only during initial setup; preserve existing local settings. Both applications also have development defaults and can start without an `.env` file. For backend runtime dependencies only, install `requirements.txt` instead of `requirements-dev.txt`.

## Quick start — macOS / Linux

Backend, from the repository root:

```bash
cd backend
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
if [ ! -f .env ]; then cp .env.example .env; fi
.venv/bin/python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Frontend, in another terminal from the repository root:

```bash
cd frontend
if [ ! -f .env ]; then cp .env.example .env; fi
npm ci
npm run dev
```

## Project structure

```text
Z-Meet/
├── .editorconfig
├── .gitignore
├── README.md
├── frontend/
│   ├── .env.example
│   ├── eslint.config.js
│   ├── index.html
│   ├── package.json
│   ├── package-lock.json
│   ├── tsconfig*.json
│   ├── vite.config.ts
│   ├── vitest.config.ts
│   ├── public/favicon.svg
│   ├── qa/mock-api-server.mjs
│   └── src/
│       ├── main.tsx
│       ├── app/router.tsx
│       ├── components/
│       │   ├── assistant/             # ChatWorkspace, ScopeFilters
│       │   ├── brand/                 # Original Z-Meet SVG Logo & Mark
│       │   ├── demo/                  # Local interactive ProductPreview & SampleChat
│       │   ├── evidence/              # Responsive EvidenceViewer panel & drawer
│       │   ├── layout/AppLayout.tsx   # Collapsible sidebar, header, mobile drawer
│       │   ├── meetings/              # JoinMeetingForm, MeetingList, ProcessingTimeline
│       │   ├── reports/               # ReportViewer & multilingual TranscriptViewer
│       │   └── ui/                    # Reusable buttons, dialogs, toasts, badges, errors
│       ├── config/                    # Public environment values
│       ├── demo/sample.ts             # Clearly labelled fictional fixtures (zero API calls)
│       ├── hooks/useRead.ts           # Read-only fetch hook
│       ├── lib/                       # Axios client, formatting, IndexedDB/localStorage, operationGuard
│       ├── pages/                     # Public, workspace, intelligence, and settings screens
│       ├── providers/                 # Theme, API status, and Workspace meeting list
│       ├── services/                  # Typed health and Z-Meet endpoint wrappers
│       ├── styles/globals.css         # Centralized tokens, editorial theme, dark mode, responsive layout
│       ├── test/                      # Vitest setup, strict network-blocking mockApi, unit/UI specs
│       └── types/                     # API and intelligence schemas
└── backend/
    ├── .env.example
    ├── requirements.txt
    ├── requirements-dev.txt
    ├── pytest.ini
    ├── storage/audio/.gitkeep
    ├── tests/
    │   ├── conftest.py
    │   └── test_api.py
    └── app/
        ├── main.py                    # App factory and lifespan
        ├── api/
        │   ├── dependencies.py
        │   └── v1/
        │       ├── router.py
        │       └── endpoints/         # Health and read-only meetings
        ├── core/                      # Settings, logging, exceptions
        ├── audio/
        ├── transcription/
        ├── llm/
        ├── services/meeting_service.py
        ├── workflows/
        ├── agents/
        ├── rag/
        ├── database/
        ├── repositories/meeting.py
        ├── schemas/
        ├── prompts/
        └── utils/
```

All backend modules are Python packages. Provider clients are initialized when their feature runs; starting the application does not contact external providers.

## Frontend modules, routes, and limitations

The frontend uses React 19, Vite, strict TypeScript, Tailwind CSS, React Router, Axios, Lucide React, and self-hosted `@fontsource/instrument-serif` and `@fontsource-variable/inter` fonts.

| Module | Responsibility |
| --- | --- |
| `app/` | Public and workspace route definitions preserving bookmarked URLs. |
| `components/brand/` | Original Z-Meet SVG Z/waveform mark and wordmark (`public/favicon.svg` matches). |
| `components/layout/` | Collapsible desktop sidebar (persisted in `localStorage`), header, breadcrumbs, and modal `<dialog>` mobile drawer. |
| `components/demo/` & `demo/` | Fictional product preview and sample report running completely locally with zero backend requests. |
| `components/meetings/` | Validated meeting-link form, indexed/local meeting list, UUID opener, and processing timeline. |
| `components/reports/` & `components/evidence/` | Tabbed intelligence report, multilingual transcript viewer (search, speaker filter, segment selection), and responsive evidence side panel / drawer. |
| `components/assistant/` | Scoped RAG chat (`Ask Z-Meet`) with explicit-submit protection and citation viewing. |
| `lib/operationGuard.ts` | Single-flight deduplication and persistent `localStorage` request journal blocking duplicate and unguarded ambiguous retries. |
| `lib/localStore.ts` | Browser-local recent meetings list (`localStorage`) and completed transcription cache (`IndexedDB`). |
| `providers/` | Light/dark/system theme (`localStorage` + `color-scheme` + `theme-color`), read-only API status, and workspace meeting metadata. |
| `services/` | Typed endpoint wrappers for `/health`, `/meeting-bot/*`, `/meeting-intelligence/*`, and `/meeting-rag/*`. |
| `styles/globals.css` | Monochromatic pure white light (`#FFFFFF`, `#111114`, `#F4F4F7`) and obsidian dark (`#0B0B0D`, `#F5F5F7`) Liquid Glass design system (`backdrop-filter`, specular rims), bento layout (390px/768px/1440px), `:focus-visible`, `prefers-reduced-transparency`, `prefers-contrast`, `forced-colors`, and `prefers-reduced-motion`. |

| Screen | Route(s) |
| --- | --- |
| Public Landing Page | `/welcome` (zero API requests) |
| Sample Report | `/sample`, `/meetings/preview` (zero API requests) |
| Workspace Dashboard | `/`, `/workspace` |
| Meeting History | `/meetings` |
| New Meeting | `/meetings/new` |
| Meeting Detail & Processing | `/meetings/:meetingId` |
| Legacy Section Selectors | `/action-items`, `/requirements`, `/decisions` |
| Ask Z-Meet (RAG Chat) | `/assistant` |
| Historical Meeting Search | `/search` |
| Settings | `/settings` |

### Actual backend limitations reflected in the UI

- **No authentication or accounts**: single-user local development setup; recent meeting links stay in browser `localStorage`, completed transcription responses cache in `IndexedDB`, and chat history stays in tab `sessionStorage`.
- **No complete persistent meeting catalog**: meeting lists combine RAG-indexed meetings (`GET /api/v1/meeting-rag/meetings`) with browser-local entries; any meeting can be opened directly by its bot UUID.
- **No bot-departure endpoint**: no leave-bot action is exposed by the FastAPI backend.
- **Stored transcripts**: `GET /api/v1/meeting-bot/{bot_id}/transcript` reads completed normalized transcription without running a model. The transcript becomes available while the meeting report is still being prepared.
- **Read-only reports and non-streaming Q&A**: action items cannot be edited/completed, answers do not stream, and exporting reports as JSON runs client-side from an already-loaded report.
- **Unspecified metadata stays visible**: missing dates, durations, platforms, speaker names, owners, deadlines, and severities are never invented.
- **Cost protection**: reading dashboards/reports/status never triggers bots, Sarvam STT, Groq LLM calls, Gemini embeddings, or Qdrant writes; `/search` uses retrieval-only `POST /api/v1/meeting-rag/search` on explicit submit, and `/assistant` prefills suggested questions without submitting.

## Backend modules

| Module | Responsibility |
| --- | --- |
| `main.py` | `create_app()` factory, lifespan, audio-directory creation, request IDs, and middleware registration. |
| `api/v1/` | Versioned HTTP routes; converts service results to response envelopes. |
| `api/dependencies.py` | Composes service dependencies, ready for repository replacement. |
| `core/config.py` | Pydantic settings loaded from backend `.env` and process environment. Optional secrets use `SecretStr`. |
| `core/logging.py` | Central console logging with timestamps, levels, request IDs, and request durations. |
| `core/exceptions.py` | Global HTTP, validation, and unexpected-error handling. Validation responses omit submitted values; unexpected errors return a generic message. |
| `audio/` | Existing meeting recording download service. |
| `transcription/` | Existing Sarvam synchronous and Batch STT adapters. |
| `llm/` | Central asynchronous Groq adapter, structured output, retries and usage metrics. |
| `services/` | Application logic and orchestration, independent of HTTP and database implementations. |
| `workflows/` | Typed LangGraph map/reduce workflow with bounded quality retries. |
| `agents/` | Deterministic evidence validation and semantic audit result handling. |
| `rag/` | Speaker-aware chunks, Qdrant Cloud, persistent BM25, RRF fusion, context/citation checks and caches. |
| `database/` | Future persistence models, sessions, and migrations; no engine is created. |
| `repositories/` | Persistence contracts and an empty read-only meeting adapter for initial startup. |
| `schemas/` | Pydantic request/response contracts, separate from future database models. |
| `prompts/` | Trusted extraction, review, reconciliation and synthesis prompts. |
| `utils/` | Future small shared utilities; domain logic belongs in its owning module. |
| `storage/audio/` | Local audio storage location, created at startup and ignored by Git. It is not publicly served. |
| `tests/` | Isolated app-factory fixtures and HTTP contract tests using temporary audio storage. |

The dependency direction is `routes → services → repositories / integration adapters`. Keep external provider calls in their adapters. Groq is accessed through LangChain's `langchain-groq` and `langchain-core`; LangGraph controls execution. No local LLM or ORM is introduced.

## RAG storage

Use your locally hosted Qdrant server. On Windows, start the project-local server with:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\start-qdrant.ps1
```

The script downloads the official Windows Qdrant v1.20.4 binary on first use,
verifies its SHA256 checksum, and starts it in the background on `127.0.0.1:6333`.
It stores data persistently in `backend/data/qdrant/` and logs in
`backend/data/qdrant-runtime/`. Run it again after restarting Windows; an already
ready server is reused. Docker and Qdrant Cloud are not required.

Set these values in `backend/.env`, then restart the backend:

```dotenv
QDRANT_URL=http://127.0.0.1:6333
QDRANT_API_KEY=
```

Unauthenticated HTTP is accepted only for loopback addresses. For Qdrant Cloud, use its HTTPS URL and API key. Gemini embeddings still require `GEMINI_API_KEY` in either mode.

Meeting dates use `MEETING_TIMEZONE` (set to `Asia/Kolkata` for this local setup).
The transcription pipeline saves the bot's actual join/exit timestamps and duration;
report generation does not guess them. For existing meetings, **Sync date & time**
updates the saved report and indexed metadata without regenerating embeddings.
It fetches existing bot details and does not start recording or transcription.

Ask Z-Meet uses compact citation references and strict JSON schema output on
supported Groq models. Citation metadata is filled from stored evidence and checked
against the original transcript. Answer generation uses one request without
automatic format fallback or repair calls.

## Automatic meeting processing

New meetings automatically follow this flow:

Paste the meeting link and press Enter or **Continue** to open the meeting-title
popup. Enter an optional title, then select **Join meeting**. Your title is saved
on the server and carried into the report and search index; later provider
metadata refreshes preserve it.

`Recording ends -> audio retrieval -> Sarvam transcription -> Groq report -> local Qdrant indexing`

The backend owns the workflow, so closing the browser does not stop processing.
Keep the backend and local Qdrant running. Recording status is checked every
10 seconds; the frontend displays progress and reads the completed transcript
as soon as it is saved. The **End meeting** button lets you end the bot's recording
and proceed with automatic processing.

Progress is stored in each meeting's `processing.json`. Completed transcription
and reports are reused. Waiting stages resume after a restart; interrupted paid
stages are reconciled with saved results and paused if their outcome is uncertain.
Failed paid stages are not automatically repeated.

Existing meetings can opt in using **Process automatically**. Joining through the
API enables processing by default; send `auto_process: false` for manual processing.
`POST /api/v1/meeting-bot/{bot_id}/process` enables or explicitly resumes a workflow,
and `GET /api/v1/meeting-bot/{bot_id}/processing` reads progress without starting work.
Already saved meetings are not enrolled merely by starting the app.

## Environment configuration

Backend configuration follows the [FastAPI Pydantic settings pattern](https://fastapi.tiangolo.com/advanced/settings/). Process environment variables override `.env` values. The backend `.env` path and relative audio paths resolve from `backend/`, independent of the working directory.

| Backend variable | Initial value / purpose |
| --- | --- |
| `APP_NAME` | `Z-Meet API` |
| `APP_ENV` | `development`; also accepts `test` and `production`. |
| `LOG_LEVEL` | `INFO` |
| `CORS_ORIGINS` | JSON array containing `http://localhost:5000` and `http://127.0.0.1:5000`. |
| `AUDIO_STORAGE_DIR` | `storage/audio`; absolute paths are also accepted. |
| `SARVAM_API_KEY` | Empty; reserved for transcription. |
| `GROQ_API_KEY` | Required for new intelligence generation; stored as `SecretStr`. |
| `GROQ_MODEL` | `openai/gpt-oss-20b` by default; configurable. |
| `DATABASE_URL` | Empty; reserved for persistence. |
| `QDRANT_URL` | Local server URL (`http://127.0.0.1:6333`) or a Qdrant Cloud HTTPS URL. |
| `QDRANT_API_KEY` | Empty for an unauthenticated loopback server; required for Qdrant Cloud. |

Frontend configuration:

```dotenv
VITE_API_BASE_URL=http://127.0.0.1:8000/api/v1
```

Use the complete API base URL, including `/api/v1`. Vite exposes `VITE_*` values to the browser and embeds them at build time. Keep all provider keys and database credentials exclusively in the backend environment. Restart the development server or rebuild the frontend after changing its environment values. When serving the built frontend on another origin (including preview port `4173`), add that exact origin to backend `CORS_ORIGINS`.

## API contracts

| Method | Endpoint | Initial behaviour |
| --- | --- | --- |
| GET | `/api/v1/health` | Process liveness; no external dependency checks. |
| GET | `/health` | Convenience alias for process liveness. |
| GET | `/api/v1/meetings` | Returns `[]` with an explicit message that meeting storage is not configured. |
| GET | `/api/v1/meetings/{uuid}` | Returns an enveloped `404` until persistence is implemented. Invalid UUIDs return an enveloped `422`. |

Successful application response:

```json
{
  "success": true,
  "message": "Service is healthy.",
  "data": { "status": "ok", "service": "Z-Meet API", "version": "0.1.0" },
  "error": null,
  "request_id": "generated-uuid"
}
```

Error response:

```json
{
  "success": false,
  "message": "Meeting not found.",
  "data": null,
  "error": { "code": "HTTP_404", "details": [] },
  "request_id": "generated-uuid"
}
```

Application responses also include `X-Request-ID`. HTTP, validation, and unexpected errors preserve appropriate HTTP status codes. CORS preflight responses and framework documentation endpoints use their native formats. CORS permits `GET`, `POST`, `DELETE` and `OPTIONS`. Liveness does not assert that provider credentials are configured.

## Verification and production build

Backend tests, from `backend/`:

```powershell
.\.venv\Scripts\python.exe -m pytest
```

On macOS/Linux use `.venv/bin/python -m pytest`. The suite checks startup without integrations, audio directory creation, health responses, empty meetings, missing/invalid IDs, unknown routes, allowed/disallowed CORS origins, and sanitised validation/server errors.

Frontend checks, from `frontend/`:

```powershell
npm.cmd run typecheck
npm.cmd run lint
npm.cmd test
npm.cmd run build
npm.cmd run preview
```

For isolated frontend QA without touching live providers or the user's Qdrant server, run the mock API server in one terminal and point Vite to it in another:

```powershell
npm.cmd run qa:api
```

```powershell
$env:VITE_API_BASE_URL = "http://127.0.0.1:8011/api/v1"
$env:VITE_QA_MODE = "true"
npm.cmd run dev
```

On macOS/Linux use `npm` instead of `npm.cmd`. The build command also runs TypeScript checks. Vite writes static production assets to `frontend/dist/`; preview serves them at <http://127.0.0.1:4173>. Configure the eventual frontend host to rewrite application routes to `index.html` so direct React Router links work. The Vite preview server is for local build verification.

Runtime Python requirements and test tooling are separated in `requirements.txt` and `requirements-dev.txt`. The test-only HTTPX2 dependency follows the current [Starlette TestClient integration](https://www.starlette.io/testclient/). Frontend dependencies are locked in `package-lock.json` for repeatable `npm ci` installs.

# z-meet
