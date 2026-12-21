# Deploy Z-Meet: Vercel frontend and Render backend

The browser runs the React application on Vercel and calls the HTTPS API on
Render. A separate Qdrant service on Render stores semantic vectors; a Render persistent disk stores
recordings, transcripts, reports, SQLite metadata, keyword search and caches.
Local development stays at frontend port 5000 and backend port 8000.

## 1. Push this checkout to your Git repository

Commit the application, `render.yaml`,
`backend/requirements-production.txt` and `frontend/vercel.json`.
Do not commit `.env`, provider keys, `backend/data`, audio or virtual environments.
The included `.gitignore` excludes local configuration and runtime data.

This checkout uses Meeting BaaS for meeting bots. It has no `app/browser`
Playwright engine. If your previous Render log mentions that engine, verify the
connected repository and branch before deploying this version.

## 2. Create the Vercel project

Import the repository and set **Root Directory** to `frontend` and **Node.js**
to `24.x`. The included `vercel.json` selects Vite, runs `npm ci` and
`npm run build`, publishes `dist`, and rewrites React routes to `index.html`.

Note the production domain assigned to the project, for example
`https://your-z-meet.vercel.app`. Finish the production deployment after step 3,
when the backend URL is known. A build without `VITE_API_BASE_URL` fails with
an explicit configuration error rather than shipping the local API address.

## 3. Deploy the backend on Render

In Render, choose **New > Blueprint**, connect the same repository and branch,
and select the root `render.yaml`. It creates the native Python web service
`z-meet-api` and `z-meet-qdrant`, each with its own persistent disk. Both
services and disks are paid resources; review Render's estimate before creating them.

Provide the prompted environment variables:

| Variable | Value |
| --- | --- |
| `CORS_ORIGINS` | JSON array of exact frontend origins, e.g. `["https://your-z-meet.vercel.app"]` |
| `MEETING_BAAS_API_KEY` | Meeting BaaS key for joining/recording meetings |
| `SARVAM_API_KEY` | Sarvam transcription key |
| `GROQ_API_KEY` | Groq key for reports and answers |
| `GEMINI_API_KEY` | Gemini key for embeddings |
| `QDRANT_URL` | Your Qdrant Render service HTTPS URL, without `:6333` |
| `QDRANT_API_KEY` | Automatically copied from the Qdrant service by the Blueprint |

Origins have no path or trailing slash. Add a custom frontend domain to the same
JSON array when you use one. Preview deployments have different origins: add only
the specific previews you intend to use, or point previews at a separate backend.
Do not allow every `*.vercel.app` domain.

The Blueprint pins Python 3.14.6 (matching local verification) and direct runtime
dependencies. Render starts Uvicorn on `0.0.0.0:$PORT` with one worker and no
development reloader. Tokenizer data is downloaded during the build and kept
in `.cache/tokenizers`, so meeting requests do not download it.
The Blueprint sets `PORT=8000`; the public API URL still uses ordinary HTTPS
without `:8000`. Health checks use `/api/v1/health`.

If configuring an existing Render service manually, use these settings:

| Setting | Value |
| --- | --- |
| Runtime | Python 3 |
| Root Directory | `backend` |
| Build Command | `python -m pip install -r requirements-production.txt && python -m app.llm.token_budget` |
| Start Command | `python -m uvicorn app.main:app --host 0.0.0.0 --port $PORT --workers 1` |
| Health Check Path | `/api/v1/health` |
| Disk Mount Path | `/var/data/zmeet` |

Apply **all** environment values from `render.yaml`, including `PYTHON_VERSION`,
`PORT=8000` and `TIKTOKEN_CACHE_DIR=.cache/tokenizers`. Replace the old start
command and browser-engine settings. Store every writable meeting directory on
the persistent disk:

```dotenv
AUDIO_STORAGE_DIR=/var/data/zmeet/audio
RECORDING_STORAGE_DIR=/var/data/zmeet/recordings
SARVAM_BATCH_OUTPUT_DIR=/var/data/zmeet/transcripts
INTELLIGENCE_STORAGE_DIR=/var/data/zmeet/intelligence
RAG_STORAGE_DIR=/var/data/zmeet/rag
```

After deployment, open:

```text
https://your-api.onrender.com/api/v1/health
https://your-api.onrender.com/docs
```

Health confirms process startup; it does not check provider keys or Qdrant.
Keep one backend instance: the current queues and SQLite repositories are local
to this process. Deployments can interrupt active work; check operation status
after a restart before retrying a provider operation.

## Self-hosted Qdrant on Render (no Docker)

Create/deploy `z-meet-qdrant` first. The Blueprint uses the official Qdrant
v1.20.4 Linux executable with a pinned SHA-256 checksum and an empty database.
It generates `QDRANT__SERVICE__API_KEY` and copies that key to the backend.
After Render assigns the Qdrant service its public HTTPS URL, set backend
`QDRANT_URL=https://YOUR-QDRANT-SERVICE.onrender.com` and redeploy the backend.
Use the public HTTPS URL: the backend intentionally rejects non-loopback HTTP.
TLS is terminated by Render; never send the key over a plain HTTP URL.

For manual creation, choose **New > Web Service**, connect this repository and
use **Python 3**, root directory `services/qdrant`, build command
`python build.py`, and start command `./qdrant --config-path render-config.yaml`.
Set `PYTHON_VERSION=3.14.6`, `PORT=6333`, and
`QDRANT__SERVICE__API_KEY` to a strong random secret. Attach a persistent disk
at `/var/data/qdrant`, and use `/readyz` for health checks.
Set the backend's `QDRANT_API_KEY` to exactly the same secret.
Do not add this secret to Vercel or commit it to Git.

The Qdrant API is exposed through Render HTTPS and protected by its API key;
CORS and gRPC are disabled. A missing dashboard/static folder warning is harmless:
this binary deployment supplies the database API, not the optional dashboard.
Verify `/readyz` responds successfully and an authenticated `/collections`
request returns an empty list before indexing your first meeting.
The Linux executable cannot be run on this Windows development machine; verify
startup and persistence after Render deploys it.

## 4. Connect and deploy Vercel

In the Vercel project's **Settings > Environment Variables**, set:

```dotenv
VITE_API_BASE_URL=https://your-api.onrender.com/api/v1
```

Set this for Production and for any Preview environment you use, then deploy
or redeploy. Vite embeds this public URL at build time. Provider keys belong
only in Render; never add them as `VITE_*` variables.

## 5. Verify the deployed application

1. Open the frontend and confirm that API status is connected.
2. Open `/meetings` and `/assistant` directly, then refresh each page. The
   Vercel rewrite must return the application rather than a 404.
3. Complete one intended meeting workflow, then index its saved transcript.
   Indexing and answers consume provider quota.
4. Check that index status completes and semantic search works. Render cannot
   connect to Qdrant on your computer at `localhost:6333`.
5. After the first saved meeting, restart the Render service and confirm its
   transcript, report and index metadata are still present.

Existing local meetings are not uploaded automatically. Back up local data before
any migration. A new hosted Qdrant collection starts empty; index the transferred
source meetings on the hosted app. Preserve the same embedding model and vector
dimension (768) or use a separate collection; never overwrite an incompatible
collection. Back up the Render disk and Qdrant data independently.

## Access and current limitations

This application has no authentication or per-user authorization. Anyone who can
reach its API can use its endpoints and consume configured provider quota. CORS
is not access control. Use an access gateway that protects **both** frontend and
API before hosting private meeting data or exposing provider-backed operations
to the public. This deployment configuration does not add account security.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| Browser cannot reach API | `VITE_API_BASE_URL` includes HTTPS and `/api/v1`; redeploy Vercel after changes |
| CORS blocked | Render `CORS_ORIGINS` contains the exact Vercel/custom origin as a JSON array |
| Gemini timeout | Render outbound connectivity and the configured Gemini key/model/quota |
| Qdrant connection failure | Qdrant Render HTTPS URL and matching service API key; no local PC address |
| Data disappears on restart | Disk is mounted at `/var/data/zmeet`; all five storage paths match the Blueprint |
| Playwright executable missing | Confirm repository/branch: this checkout does not use Playwright; do not reuse another revision's start command |

References: [Render Blueprints](https://render.com/docs/blueprint-spec),
[Render FastAPI hosting](https://render.com/docs/deploy-fastapi), and
[Vite on Vercel](https://vercel.com/docs/frameworks/frontend/vite).
