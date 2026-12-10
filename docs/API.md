# API

FastAPI generates the OpenAPI schema at `/openapi.json` and interactive documentation at `/api/docs`. The API is versioned under `/api/v1`. This reference is expanded alongside implementation phases.

## Initial endpoints

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Container liveness check |
| GET | `/api/v1/system/check` | Dependency readiness and setup diagnostics |
| GET | `/api/v1/auth/status` | Whether the local account still needs setup |
| POST | `/api/v1/auth/setup` | Create the one local account and start a session |
| POST | `/api/v1/auth/login` | Start a local session |
| POST | `/api/v1/auth/logout` | Clear the local session cookie |
| GET | `/api/v1/auth/me` | Return the signed-in user |
| POST | `/api/v1/videos/metadata` | Validate a YouTube link and inspect title and formats |
| POST | `/api/v1/jobs` | Persist consent and enqueue a video download/transcription job |
| GET | `/api/v1/jobs` | List the current user's jobs |
| GET | `/api/v1/jobs/{id}` | Read job progress and status |
| GET | `/api/v1/jobs/{id}/events` | Read the job timeline |

The local application listens on `http://localhost:8000` by default.

`POST /api/v1/jobs` requires `consent: true`; the consent boolean and database timestamp are persisted with the job. The API canonicalizes links to one video and rejects non-YouTube hosts and playlist-only URLs.
