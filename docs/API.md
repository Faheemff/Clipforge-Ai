# API reference

FastAPI generates OpenAPI at `/openapi.json` and interactive docs at `/api/docs`. All application routes use `/api/v1`. The API binds to `127.0.0.1:8000` in the local Compose stack. Except `/health`, `/api/v1/auth/status`, setup, login, and logout, routes require the local session cookie.

## Health and local auth

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Container liveness check |
| GET | `/api/v1/system/check` | Authenticated dependency and storage diagnostics; never returns credential values |
| GET | `/api/v1/auth/status` | Whether one-time account setup is required |
| POST | `/api/v1/auth/setup` | Create the single local account and set an HttpOnly session cookie |
| POST | `/api/v1/auth/login` | Verify password and start a local session |
| POST | `/api/v1/auth/logout` | Clear the session cookie |
| GET | `/api/v1/auth/me` | Current local user |

## Sources, jobs, and clips

`POST /api/v1/jobs` requires a canonical YouTube video URL and `consent: true`. The boolean and consent timestamp are persisted. A false value is rejected. The endpoint validates one source video and queues a Celery task; it does not start final rendering.

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/v1/videos/metadata` | Inspect source title, channel, duration, thumbnails, available heights, formats, and HDR state |
| POST | `/api/v1/jobs` | Save consent, options, and queue source intake/analysis |
| GET | `/api/v1/jobs` | List owner-scoped jobs |
| GET | `/api/v1/jobs/{job_id}` | Read status, progress, and ETA |
| GET | `/api/v1/jobs/{job_id}/events` | Read ordered progress events |
| GET | `/api/v1/jobs/{job_id}/clips` | Read ranked suggestions and proxy URLs |
| PATCH | `/api/v1/jobs/{job_id}/clips` | Save selection and editable cut points; values are snapped to transcript sentence boundaries |
| POST | `/api/v1/jobs/{job_id}/render` | Queue final rendering of selected clips |
| POST | `/api/v1/jobs/{job_id}/retry` | Retry a failed intake/render task |
| POST | `/api/v1/jobs/{job_id}/cancel` | Cancel a queued/running job and request task revocation |
| DELETE | `/api/v1/jobs/{job_id}` | Delete the job and its private media objects |
| GET | `/api/v1/clips/{clip_id}/download` | Download one owned rendered clip |
| GET | `/api/v1/jobs/{job_id}/download.zip` | Download all selected rendered clips in an archive |

The dashboard polls job status and events while work is active. The worker downloads and transcribes in temporary storage, emits persisted step events, creates low-resolution previews for review, and waits for the render action before final encode.

## Agents and channel data

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/v1/agents` | List the seven supported agents |
| POST | `/api/v1/agents/{agent_type}/run` | Run an agent with validated input |
| POST | `/api/v1/agents/chat` | Run one agent with a chat message and recent owner-scoped memory |
| GET | `/api/v1/agents/runs` | List recent runs |
| GET | `/api/v1/agents/runs/{run_id}` | Read result and ordered, redacted tool steps |
| POST | `/api/v1/agents/runs/{run_id}/retry` | Retry an agent request |
| GET | `/api/v1/agents/runs/{run_id}/download` | Download a generated video asset |
| GET | `/api/v1/agents/today` | Read today's persisted planner suggestions |
| GET | `/api/v1/channel/profile` | Read the owner's niche, goals, stats, and brand kit |
| PUT | `/api/v1/channel/profile` | Update the channel profile |
| POST | `/api/v1/analytics/import` | Import and normalize a bounded YouTube Studio CSV upload |
| GET | `/api/v1/analytics/imports` | List prior owner-scoped analytics imports |

## Settings

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/v1/settings` | Read defaults, brand kit, and provider-key presence flags |
| PUT | `/api/v1/settings` | Update creator defaults, brand kit, providers, and encrypted credentials |

Secret values are write-only: the API returns presence flags, not the stored values. OpenAPI response schemas are authoritative for request fields, bounds, and response shapes.
