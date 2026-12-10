# ClipForge AI

ClipForge is a local-first studio for finding short-form moments in YouTube videos and building a practical channel publishing workflow. The web app and API run on your PC; background video work runs in an isolated Celery worker; private RustFS or S3-compatible storage holds previews and final clips for the configured retention period.

## What it includes

- A YouTube link intake flow that checks the title, channel, duration, available source resolutions, HDR formats, and requires explicit rights consent before creating a job.
- Background download, 15-minute audio chunk transcription with word timestamps, transcript and scene/audio scoring, ranked suggestions, low-resolution previews, editable sentence-aligned cut points, and a separate render action.
- FFmpeg proxy and final clip rendering with aspect-aware crop, optional face-centered crop, burned captions, normalized audio, CPU encoding, and hardware encoder detection with CPU fallback.
- Per-clip metadata, authenticated downloads, and ZIP delivery. Files reach your PC through the browser download flow.
- A local account, owner-scoped settings, encrypted provider credentials, channel profile, reviewable agent runs and tool steps, CSV analytics import, and deterministic local agent fallbacks.
- A Celery beat service for daily planning and retention cleanup while the Compose stack is running.

Virality scores are ranking hints, not predictions. Review the source, suggestions, captions, and metadata before publishing.

## Architecture

```mermaid
flowchart LR
  Browser[Next.js App Router] -->|HTTP and job polling| API[FastAPI]
  API --> DB[(PostgreSQL)]
  API --> Queue[Redis]
  Queue --> Worker[Celery worker]
  Beat[Celery beat] --> Queue
  Worker -->|download, transcribe, analyze, render| Temp[Worker temp directory]
  Worker --> Store[(RustFS or S3-compatible storage)]
  API --> Store
  Worker --> AI[Optional LLM, image, and speech providers]
```

## Prerequisites

- Docker Desktop with the Linux container engine on Windows or macOS, or Docker Engine plus the Compose v2 plugin on Linux.
- At least 8 GB RAM and several GB of free storage. Transcription model downloads and source video size add to this. CPU-only processing works; a GPU is optional.
- A current browser. No AI provider key is required for the local fallback flows. Configure provider keys in Settings when you want provider-backed generation.

### Windows

1. Install Docker Desktop and enable its WSL 2 Linux engine.
2. Open this repository in PowerShell.
3. Copy the environment template: `Copy-Item .env.example .env`.
4. Set a private `APP_SECRET_KEY` in `.env`. For example, `python -c "import secrets; print(secrets.token_urlsafe(48))"`.
5. Start with `docker compose up --build -d` or double-click `start.bat`.
6. Open [http://localhost:3000](http://localhost:3000) and create the local account.

### macOS and Linux

1. Install Docker Desktop or Docker Engine with Compose v2.
2. Copy `.env.example` to `.env` and set a private `APP_SECRET_KEY`.
3. Run `docker compose up --build -d`.
4. Open [http://localhost:3000](http://localhost:3000) and create the local account.

Keep the first-run account credentials in a password manager. The application binds its web, API, and RustFS ports to localhost. Change the sample database and S3 credentials before exposing or moving any component outside the local machine.

## Start and stop

```bash
docker compose up --build -d
docker compose ps
docker compose logs -f --tail=100
docker compose down
```

`make dev` starts the stack in the foreground. `make up`, `make down`, and `make logs` are convenience targets. To preserve database, object storage, and Redis data, do not pass `-v` to `docker compose down`. Removing named volumes permanently deletes that data.

The first start builds the worker image and downloads dependencies. The first transcription can download the configured faster-whisper model. Use **System Check** in the app to inspect database, queue, FFmpeg, private storage, disk, and optional LLM readiness.

## Provider keys

Keys are optional. Enter them in **Settings**; secret values are encrypted before they are stored in the database, and the API only returns whether a key is present. The encryption key is derived from `APP_SECRET_KEY`, so keep that value private and back it up securely or saved credentials cannot be decrypted after a change.

- **OpenAI**: create a key in the [OpenAI API keys page](https://platform.openai.com/api-keys), then choose the provider and model in Settings.
- **Anthropic**: create a key in the [Anthropic Console](https://console.anthropic.com/settings/keys), then choose the provider and model in Settings.
- **Gemini**: create a key in [Google AI Studio](https://aistudio.google.com/apikey), then choose the provider and model in Settings.
- **Ollama**: install Ollama on the host, pull a model, then point `OLLAMA_BASE_URL` at it. For Docker Desktop, use `http://host.docker.internal:11434`.
- **Image and speech generation**: configure an image provider and a speech provider separately. The local video fallback uses generated graphic cards, espeak-ng narration, FFmpeg captions, and a simple generated music bed; it does not require a paid service.
- **YouTube OAuth**: publishing and scheduling through YouTube is not wired into this release. Agent outputs include copy-ready text for manual publishing.

Do not commit `.env`, provider keys, OAuth secrets, or downloaded media.

## Process a video

1. Open **Create**, paste a single-video YouTube URL, and inspect the source metadata and formats.
2. Read the rights notice and check **I own this video or have permission to use it**. The consent and timestamp are saved with the job.
3. Set clip length, output format, captions, and suggestion count. HDR is available only when yt-dlp reports an HDR source format.
4. Wait for analysis. Select clips, review the preview and transcript-based suggestion, and adjust the cut handles if needed.
5. Choose **Generate**. Download a clip or the job ZIP. The browser saves the output on your PC; the app does not write directly to a folder without a browser-supported file picker.

Source media and intermediates are handled by the worker in its temporary workspace. The worker removes those temporary files after processing and removes the private source object after selected renders finish or the job is cancelled/deleted. Previews and completed outputs remain in object storage until the configured retention cleanup. The Docker named volume containing temporary worker files resides inside Docker's data area on the host disk and is cleaned by the worker.

## Agents and sample data

The **Agents** page supports a 12-month strategist, daily planner, script/story writer, video storyboard and render flow, SEO advisor, CSV analytics advisor, and a seven-day repurposing planner. Runs persist their inputs, validated output, and ordered tool log. When a text provider is not configured or returns invalid output twice, the app uses a local deterministic fallback. Daily plans are also generated by the beat scheduler at 06:00 Asia/Karachi while the stack is running.

To add clearly labeled sample channel and agent history to an existing account, run from `apps/api` after starting the stack:

```bash
python -m app.db.seed --username YOUR_LOCAL_USERNAME
```

The command is idempotent and does not create fake completed video jobs or rendered files.

## Development and checks

Python commands are run from `apps/api`; Node commands from `apps/web`.

```bash
# API
python -m pip install -e ".[dev,media]"
ruff format --check app tests
ruff check app tests
mypy --strict app
python -m pytest

# Web
npm ci
npm run lint
npm run typecheck
npm run test
npm run build
npm run test:e2e
```

Install the repository hooks once with `pre-commit install` after installing the API dev dependencies. The hooks run Ruff, strict mypy, Prettier, ESLint, and TypeScript checks.

The media integration test creates a 12-second fixture with FFmpeg and checks the rendered proxy with FFprobe and a decode pass. Playwright covers the browser's create-to-download interaction against controlled API fixtures; it is not a substitute for the FFmpeg integration test. `npx playwright install chromium` installs its browser if it is not already available.

## Worker deployment

The worker container is in `apps/api/Dockerfile.worker` and can run separately from the browser/API stack. For a cloud VM or VPS, build and push the image, provide network access to the same PostgreSQL, Redis, and S3-compatible bucket as the API, configure the `DATABASE_URL`, `REDIS_URL`, `S3_*`, `APP_SECRET_KEY`, and provider/model environment variables, mount an adequately sized temporary volume at `TEMP_ROOT`, and run:

```bash
celery -A app.worker.celery_app:celery worker --loglevel=INFO --concurrency=2
```

The deployment must also run one Celery beat process for daily plans and retention cleanup. Do not run multiple beat schedulers against the same deployment. Keep API and worker on private networking, use managed secrets, and ensure the object bucket is private.

The image can also be run as a Cloud Run Job with a finite execution timeout and a private Redis/PostgreSQL/S3 endpoint, but the worker is a long-lived Celery consumer. A continuously available worker on Cloud Run requires a platform-specific always-on process arrangement or a task-dispatch adapter; the stock Compose worker is not a request-driven Cloud Run service. The Cloud Run path has not been validated here.

## Troubleshooting

- **Docker engine unavailable**: start Docker Desktop and wait for the Linux engine to become healthy, then run `docker info` and retry Compose.
- **Worker remains unhealthy or jobs stay queued**: inspect `docker compose logs worker redis postgres rustfs storage-init`; check that all services are healthy and the worker sees the same private storage bucket.
- **System Check reports FFmpeg missing**: rebuild the API and worker images with `docker compose build --no-cache api worker`.
- **Transcription is slow**: CPU transcription is supported. Lower `WHISPER_MODEL` to `tiny` or `base`, or move the worker to a machine with more CPU/GPU capacity.
- **YouTube source errors**: private, age-restricted, region-blocked, live, or temporarily rate-limited sources may be unavailable. Only use videos you are allowed to process.
- **Provider output falls back locally**: confirm the provider, model, and key in Settings and re-run System Check. Secret values are never echoed back in the UI.
- **Downloads fail**: check RustFS health and retention state. The browser download endpoint streams the output through the local API, so the API needs enough temporary space for one download or ZIP at a time.

## Copyright, consent, and YouTube terms

ClipForge requires you to confirm **“I own this video or have permission to use it.”** before a job can be processed and records that consent. You are responsible for obtaining and retaining the rights to every source and output. Only use content you own or have explicit permission to process, and follow applicable copyright laws, YouTube's Terms of Service, and the rights of people shown or heard in the source. A consent checkbox is a workflow safeguard; it does not grant rights or make otherwise unauthorized downloading, transformation, or publication lawful.
#   C l i p f o r g e - A i  
 