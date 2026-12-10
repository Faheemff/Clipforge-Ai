# Architecture

ClipForge is a local-first monorepo with separate browser, API, and worker processes. The Next.js App Router calls a versioned FastAPI API over HTTP. SQLAlchemy persists account, settings, job, transcript, clip, event, channel profile, analytics, and agent-run state in PostgreSQL. Redis brokers Celery work. A worker handles source download, chunked transcription, analysis, proxy creation, final encoding, and AI story-video assembly. RustFS is the local private S3-compatible object store; the same S3 contract can target R2 or AWS S3.

```mermaid
flowchart LR
  Browser[Next.js browser app] -->|HTTP, cookie auth, polling| API[FastAPI]
  API --> DB[(PostgreSQL)]
  API --> Redis[(Redis queue)]
  Redis --> Worker[Celery media worker]
  Beat[Celery beat] --> Redis
  Worker -->|yt-dlp, faster-whisper, OpenCV, FFmpeg| Temp[Isolated worker temp directory]
  Worker --> S3[(Private RustFS or S3 bucket)]
  API --> S3
  Worker --> LLM[Optional text, image, and TTS providers]
```

## Job lifecycle

The API canonicalizes a YouTube URL, inspects available formats, validates mandatory rights consent, writes the job and consent timestamp, then enqueues the task. The worker downloads to a per-job temporary directory. FFmpeg splits audio into 15-minute chunks; faster-whisper produces word timestamps; scene-change and audio-energy markers are calculated; candidate moments are validated; proxy clips are uploaded to private storage; and transcript, suggestions, and ordered job events are persisted. The job then waits for the user to select clips and adjust boundaries. A second queued task burns captions, crops/resizes, normalizes audio, creates metadata, and stores final media. The source object and worker workspace are removed when selected rendering finishes. Retention cleanup deletes expired outputs and previews.

Long-form transcription is chunked to cap audio memory. The source itself is still downloaded as a complete file, so temporary disk use can be large for very long or high-bitrate videos. Each job is isolated and task retries are configured; the pipeline is not yet modeled as one separately resumable Celery task per stage.

## Storage lifetime

The worker workspace is temporary and is deleted in a `finally` path. Source objects are private and are deleted after rendering or job deletion/cancellation; they may remain while a user reviews suggestions so the final render can access the original. Proxy and finished objects use the configured retention period, after which the beat cleanup task removes both object and database references. Downloads are streamed through authenticated local API routes and removed from the API's temporary delivery workspace after the response closes.

## Security boundaries

- One local account is created during first-run setup. Argon2 password hashes and short-lived signed session cookies protect API routes.
- Browser/API origins default to localhost, and published Compose ports bind to loopback.
- YouTube URLs are canonicalized against an explicit hostname allow-list; subprocesses use argument arrays, never shell interpolation.
- Provider secrets are encrypted before database storage using a key derived from `APP_SECRET_KEY`. Secret values are never returned in API responses or logged.
- Jobs, clips, settings, channel profiles, imports, and agent runs are filtered by local owner ID.
- The source bucket is private; delivery endpoints verify owner access before retrieving an object.

## Runtime layout

```text
apps/web/      Next.js App Router, TypeScript, Tailwind, accessible Radix primitives
apps/api/      FastAPI routers, Pydantic contracts, SQLAlchemy models, Alembic, Celery tasks
infra/         Container and local runtime support
docs/          API, agent, architecture, decision, and prompt references
compose.yaml   PostgreSQL, Redis, RustFS, API, media worker, beat, and web services
```

The worker image is independently buildable from `apps/api/Dockerfile.worker`. A cloud VM can run the same Celery worker command with private PostgreSQL, Redis, S3, provider credentials, and a bounded temporary volume. The stock worker is a long-lived consumer; it is not a request-driven Cloud Run service without a platform-specific always-on arrangement or a task-dispatch adapter.
