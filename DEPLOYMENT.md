# Deploy Z-Meet: Vercel frontend, one native Render backend with Qdrant

The Render service runs the API on port 8000 and Qdrant privately on
127.0.0.1:6333. No Docker or Qdrant Cloud account is required. The Vercel
frontend calls the public Render HTTPS API. Local development remains unchanged.

## Render configuration

Push the latest changes before deployment. Use New > Blueprint with the root
`render.yaml` for automatic configuration, or create a Python web service manually:

| Setting | Value |
| --- | --- |
| Repository | dineshbalaks7/z-meet |
| Branch | main |
| Runtime | Python 3 |
| Root Directory | backend |
| Build Command | bash deploy/build.sh |
| Start Command | python deploy/start.py |
| Health Check Path | /api/v1/health |
| Storage mode | Temporary (Free plan) |

The Blueprint selects the Free plan with no disk. Set
`ZMEET_STORAGE_MODE=ephemeral` on an existing service. Both processes share the
instance memory; upgrade if Render reports out-of-memory failures. Keep one instance/worker:
the app uses SQLite files and process-local background queues.

The build installs pinned Python dependencies, downloads official Qdrant v1.20.4
and verifies its SHA-256 checksum, then caches tokenizer data. Startup waits for
Qdrant readiness before starting the API. If either process exits, the supervisor
stops the other and exits so Render can restart the service. SIGTERM shuts down
the API before Qdrant. Only the API binds to 0.0.0.0; Qdrant stays on loopback.

## Render environment variables

Set these values manually, or use the values already in `render.yaml`:

```dotenv
PYTHON_VERSION=3.14.6
APP_ENV=production
PYTHONUNBUFFERED=1
PORT=8000
ZMEET_STORAGE_MODE=ephemeral
TIKTOKEN_CACHE_DIR=.cache/tokenizers
AUDIO_STORAGE_DIR=data/audio
RECORDING_STORAGE_DIR=data/recordings
SARVAM_BATCH_OUTPUT_DIR=data/transcripts
INTELLIGENCE_STORAGE_DIR=data/intelligence
RAG_STORAGE_DIR=data/rag
QDRANT_STORAGE_DIR=data/qdrant
QDRANT_URL=http://127.0.0.1:6333
QDRANT_API_KEY=
GEMINI_EMBEDDING_MODEL=gemini-embedding-001
EMBEDDING_DIMENSION=768
QDRANT_COLLECTION=zmeet_meeting_knowledge
MEETING_TIMEZONE=Asia/Kolkata
```

Add your `MEETING_BAAS_API_KEY`, `SARVAM_API_KEY`, `GROQ_API_KEY` and
`GEMINI_API_KEY` in Render. Never commit keys or put them in Vercel.
Set `CORS_ORIGINS=[]` initially if the frontend domain is not known; update it to
an exact JSON array such as `["https://your-z-meet.vercel.app"]` afterward.
Origins must not contain paths or trailing slashes.

The supervisor forces the API to use the bundled loopback Qdrant. A Qdrant API
key is optional because the database is private to this machine. If you set
`QDRANT_API_KEY`, the supervisor applies that same key to the database.
Remove old `QDRANT__*` settings from Render. Do not deploy the previous separate
Qdrant service for this setup. Existing services/disks are not deleted by these
file changes; review them manually before removing any resource.

This starts an empty database in the backend writable `data/` directory.
Ephemeral mode overrides old `/var/data` environment paths, preventing the
permission error on Free services. Saved meetings and indexes may be lost on
restart or redeploy. Free services may also sleep when idle, interrupting background
meeting work. Use this setup for testing. For persistence, upgrade, attach a disk
at `/var/data/zmeet`, set `ZMEET_STORAGE_MODE=persistent`, and configure all six
storage paths under that mount. Do not migrate database files while running.

## Vercel frontend

Import the repository, choose root directory `frontend`, Vite, and Node.js 24.x.
The included `frontend/vercel.json` runs `npm ci` and `npm run build`, publishes
`dist`, and rewrites React routes to `index.html` for direct page visits.
Set this environment variable before building:

```dotenv
VITE_API_BASE_URL=https://YOUR-BACKEND.onrender.com/api/v1
```

After Vercel assigns its production domain, update Render `CORS_ORIGINS` with
that exact origin and redeploy Render. Add only preview/custom origins you intend
to use. Vercel environment changes require a frontend rebuild.

## Verify

1. Check Render logs for Qdrant readiness followed by API startup.
2. Open `https://YOUR-BACKEND.onrender.com/api/v1/health` and `/docs`.
3. Open the frontend and refresh `/meetings` and `/assistant` directly.
4. Run one intended meeting workflow and index the transcript. This uses provider quota.
5. Expect saved reports and indexes to be temporary on the Free plan.

Health is API liveness, not a test of provider keys or semantic search. The Linux
binary installer checksum has been verified locally; Linux process startup must
be confirmed on Render. This checkout uses Meeting BaaS, not a Playwright browser
engine. If old logs mention `app/browser`, verify the connected repository/branch.

The application has no login or per-user authorization. Protect both frontend
and API with an access gateway before hosting private meeting data or exposing
provider-backed operations publicly. CORS does not provide access control.

References: https://render.com/docs/blueprint-spec,
https://render.com/docs/disks, https://qdrant.tech/documentation/install/,
and https://vercel.com/docs/frameworks/frontend/vite.
