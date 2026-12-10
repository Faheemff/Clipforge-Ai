# Decisions

## 2026-12-10: local-first single-user deployment

The app starts as a single-user local studio, with a one-time account setup and JWT session planned for the auth phase. PostgreSQL, Redis, and MinIO run in Compose. Generated files are downloaded by the browser from local storage endpoints, so they reach the user's PC.

## 2026-12-10: source media lifetime

The source and intermediate assets are created only in the worker's isolated temporary workspace, not in a permanent application directory on the host. The original source may be held in the private S3-compatible bucket only while suggestions are awaiting render; it is removed after render, cancellation, deletion, or retention cleanup. Worker temp cleanup runs after success and failure. Output clips and low-resolution previews may persist according to configured retention.

## 2026-12-10: provider fallbacks

LLM, image, and speech providers are optional adapters. Core workflows must still work without paid credentials by using a deterministic local approach and must disclose that output uses fallback generation. Optional YouTube publishing requires the official API and user authorization; copy-ready export remains available without it.

## 2026-12-10: framework constraints

The application follows the requested Next.js, FastAPI/Pydantic, Celery/Redis, PostgreSQL/SQLAlchemy/Alembic, FFmpeg, and S3-compatible storage structure. Since local development may lack GPU/model downloads, CPU processing and explicit system checks are required.
