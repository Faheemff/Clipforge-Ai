# ClipForge AI implementation plan

## Product boundary

ClipForge AI is a local-first, single-user web application. The browser calls a FastAPI service; Redis/Celery runs media work in a separate worker; PostgreSQL stores jobs, clip selections, settings, and agent history; RustFS stores generated deliverables. A Docker Compose stack is the supported full deployment. A small development path (`make dev`) is provided where tools are available. Source media and intermediates stay in the worker's temporary volume and are removed after delivery or failure cleanup. Only rendered outputs and proxy previews may persist in object storage according to retention settings.

The consent record is persisted with every clip job. The interface and documentation explain copyright and YouTube Terms of Service. The app will not bypass age, private, geographic, or access controls; it reports those as actionable errors.

## Planned repository layout

```text
apps/
  web/                         Next.js App Router, TypeScript, Tailwind UI
    app/                       Dashboard, clip flow, agents, settings, system check
    components/                Accessible shared controls and layout
    lib/                       API client, schemas, browser download helpers
  api/                         FastAPI application
    app/
      api/                     Versioned routers and dependency injection
      core/                    Configuration, auth, logging, errors
      db/                      SQLAlchemy models, session, migrations
      repositories/            Persistence boundary
      schemas/                 Pydantic request/response contracts
      services/                Auth, media, jobs, storage, LLM, agents
    tests/                     Unit and API tests
  worker/                      Celery app and resumable media tasks
packages/
  shared/                      Shared API/types and design tokens
infra/                         Dockerfiles, Compose, CI, hooks, scripts
docs/                          Architecture, API, decisions, agent and prompt notes
tests/                         Integration fixtures and browser flows
```

## Database schema

- `users`: one local user, normalized username, Argon2 password hash, active flag, created time.
- `jobs`: UUID, owner, canonical source URL, video metadata, selected options JSON, consent flag and timestamp, status, progress, ETA, retry count, error code/message, worker task ID, timestamps, retention deadline.
- `job_events`: job, step, status, progress, user-safe message, structured details without secrets, timestamp; append-only timeline.
- `clips`: job, rank, source start/end, adjusted start/end, score, reason, hook, topic, selected flag, preview object key, rendered object key, generated metadata JSON.
- `settings`: owner, key, encrypted or redacted value, updated time; provider secrets never appear in logs or API reads.
- `channel_profiles`: niche, goals, stats JSON, brand kit JSON, owner, updated time.
- `agent_runs`: owner, agent type, input JSON, result JSON, status, start/end, error summary.
- `agent_steps`: run, order, tool name, input/output JSON, timestamps; excludes secrets.
- `analytics_imports`: owner, original filename, normalized row data/object key, import time.
- Alembic owns schema creation and upgrades; a seed command can create a local demo profile and agent examples.

## API contract (v1)

- `GET /health`, `GET /api/v1/system/check`: service, database, queue, storage, FFmpeg, and configured provider checks.
- `POST /api/v1/auth/setup`, `POST /api/v1/auth/login`, `POST /api/v1/auth/logout`, `GET /api/v1/auth/me`: one-time local account setup and JWT session.
- `POST /api/v1/videos/metadata`: validate YouTube URL and return title, channel, duration, thumbnail, formats, and HDR availability.
- `POST /api/v1/jobs`: create a job only with explicit consent and validated options; enqueue metadata/transcription/analysis pipeline.
- `GET /api/v1/jobs`, `GET /api/v1/jobs/{id}`, `GET /api/v1/jobs/{id}/events`: dashboard, timeline and polling progress; SSE endpoint may be added if polling does not meet UX needs.
- `PATCH /api/v1/jobs/{id}/clips`: save chosen clips and edited boundaries; `POST /api/v1/jobs/{id}/render`: enqueue only the selected clips.
- `POST /api/v1/jobs/{id}/retry`, `POST /api/v1/jobs/{id}/cancel`, `DELETE /api/v1/jobs/{id}`: lifecycle controls.
- `GET /api/v1/clips/{id}/download`, `GET /api/v1/jobs/{id}/download.zip`: authenticated delivery.
- `GET/PUT /api/v1/settings`: non-secret settings plus write-only provider credentials.
- `GET/POST /api/v1/channel`, `/api/v1/agents/{type}/run`, `/api/v1/agents/chat`, `/api/v1/agent-runs`: profile, logged agent runs, and reviewable outputs.
- `POST /api/v1/analytics/import`: CSV import and advice; YouTube OAuth/upload scheduling stays optional and off unless credentials are configured.

## Build order and quality gates

1. **Plan and skeleton:** commit this plan; create monorepo, config, Docker Compose, worker/API/web health surfaces, environment template, and Windows start script. Run lint/build/health checks that are available.
2. **Database and auth:** SQLAlchemy models, Alembic baseline, startup/setup/login, JWT, rate limiting, CORS, and API tests. Run unit/API tests and commit.
3. **Ingestion and transcription:** strict YouTube URL validation, metadata/formats, worker temp directory lifecycle, yt-dlp download, FFmpeg audio extraction, faster-whisper adapter, and user-safe error translation. Test with a generated short fixture and commit.
4. **Analysis and suggestions:** scene/audio markers, transcript segmentation, optional provider abstraction (OpenAI/Anthropic/Gemini/Ollama), schema-checked scoring with deterministic fallback, candidate boundary snapping, previews and editable suggestions. Test boundaries and API contract; commit.
5. **Rendering:** selected-only render tasks, aspect-ratio framing, captions/styles, loudness normalization, quality capped by source, hardware detection and CPU fallback, optional branding. Test output metadata and commit.
6. **Metadata and delivery:** clip title/description/hashtags/comment/thumbnail copy, object storage, signed/authenticated downloads, ZIP and browser folder picker fallback, cleanup/retention. Test delivery and cleanup; commit.
7. **Job dashboard:** responsive, accessible job list/detail, progress/timeline, selection and edit UI, cancel/retry/delete, disk/storage meter, empty/loading/error states. Run web lint/build and API integration checks; commit.
8. **Agent framework:** DB-backed runs and steps, strategist, planner, script/story, video generation, SEO, analytics CSV, repurposing, chat, and optional upload integration with manual fallback. Run tests and commit.
9. **Settings and system check:** provider/key settings, storage/retention/caption/brand configuration, onboarding, dependency diagnostics. Run tests and commit.
10. **Quality and docs:** pytest, Vitest, Playwright, ruff, mypy strict, eslint, prettier, Docker smoke run, sample media pipeline; fix failures. Complete docs, CI, hooks, and final commit.

Every phase ends with the available checks being run before the next phase. If a local infrastructure dependency (for example Docker daemon, model download, or external YouTube access) is unavailable, record the exact skipped check and reason; do not claim it passed.

## Core security and reliability decisions

- Only canonical YouTube domains/URL forms pass the media URL validator; downloads are delegated to yt-dlp with argv arrays and strict options, never shell interpolation.
- One-user auth is password-hashed and JWT-backed. APIs default closed until setup/login; CORS only allows configured localhost origins.
- Secrets are environment variables or write-only encrypted settings. Provider keys and raw authorization data are filtered from structured logs.
- Each worker step is idempotent, updates durable job/event state, uses retry/backoff, and can end in a dead-letter state. Cancellation is checked at safe step boundaries.
- File names/object keys are generated from UUIDs and sanitized metadata. Temporary workspaces are per-job and removed in `finally` blocks.
- Long media is processed as bounded chunks; rendering concurrency and model size are configurable.

## Acceptance criteria

- `docker compose up` starts web, API, worker, PostgreSQL, Redis, and RustFS with health checks.
- The user can set up/login, inspect YouTube metadata, create a consented job, review/select/edit candidates, render selected shorts, and download files/ZIP.
- The user can run each configured agent, inspect saved steps/results, and import analytics CSV.
- No unfinished TODOs/stubs are shipped in the implemented scope. Integrations requiring user credentials clearly explain their setup and have an operational local fallback.
- Automated checks are run and reported accurately; video output is probed for playback, resolution, and captions when rendering dependencies are available.
