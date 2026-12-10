# Architecture

ClipForge is a local-first monorepo with separate browser, API, and worker processes. The browser uses Next.js App Router and calls the versioned FastAPI API. FastAPI validates requests and persists durable state through SQLAlchemy. Long-running video work is queued in Redis and performed by Celery workers. PostgreSQL stores application state; MinIO provides S3-compatible storage for proxies and rendered clips. Each job uses an isolated worker temp directory for source media and intermediates, which are removed automatically.

```mermaid
flowchart LR
  Browser[Next.js browser app] -->|HTTP / SSE| API[FastAPI]
  API --> DB[(PostgreSQL)]
  API --> Redis[(Redis queue)]
  Redis --> Worker[Celery media worker]
  Worker -->|temporary source + FFmpeg| Temp[Ephemeral workspace]
  Worker -->|outputs| S3[(MinIO / S3-compatible storage)]
  API --> S3
  Worker --> LLM[Optional LLM provider]
```

Docker Compose is the supported local launch. The worker image is separately buildable and uses the same configuration contract for cloud deployment. The media source and intermediate files are never stored on the host's permanent media folders; Docker's temporary processing volume is isolated and cleaned by the worker.
