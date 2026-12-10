# Decisions

## 2026-12-10: local-first single-user deployment

ClipForge starts as a single-user local studio with one-time account setup, Argon2 password hashing, and short-lived signed HttpOnly session cookies. PostgreSQL, Redis, and RustFS run in Compose. Generated files are downloaded through owner-checked browser/API routes so they reach the user's PC.

## 2026-12-10: source media lifetime

The source and intermediates are downloaded and processed in the worker's isolated temporary workspace, not saved to a permanent application folder. The original may remain in a private S3-compatible bucket while the user reviews suggestions; it is removed after selected renders finish, a job is cancelled/deleted, or cleanup runs. The Docker named temp volume is stored in Docker's data area on the host and must have enough capacity for the full source. Output clips and previews remain according to retention settings.

## 2026-12-10: provider fallbacks

Text, image, and speech providers are optional adapters. Core content planning and story video generation have deterministic/local fallback paths. Fallback output is labeled in agent steps. Secret values are encrypted using a key derived from `APP_SECRET_KEY`; rotating that value without re-entering keys makes stored credentials unreadable.

## 2026-12-10: format and HDR safety

Output dimensions are capped to the downloaded source dimensions. HDR is exposed only when YouTube metadata reports an HDR format. When requested, the worker checks the downloaded stream metadata and encodes supported BT.2020 PQ or HLG sources as 10-bit HEVC with source transfer metadata. Other sources are rejected for HDR output. This path is unit checked but still needs playback validation with a real HDR sample.

## 2026-12-10: face framing and diarization

Automatic framing uses OpenCV Haar cascade face detections sampled across the selected section and computes a stable center. It does not track a speaker continuously or perform speaker diarization. Transcript word timestamps and speech gaps provide boundary hints only.

## 2026-12-10: local publishing

Generated SEO and scheduling suggestions are copy-ready, but YouTube OAuth upload scheduling and email/desktop notifications are not enabled. The app does not promise virality; scoring is a review aid.

## 2026-12-10: worker deployment

The worker image uses the same environment contract as the API and is suitable for a long-lived Celery process on a VM. Cloud Run is not a drop-in consumer runtime; deployment there needs always-on worker configuration or a task dispatch adapter and must be validated independently.

## 2026-12-10: framework constraints

The application follows the requested Next.js, FastAPI/Pydantic, Celery/Redis, PostgreSQL/SQLAlchemy/Alembic, FFmpeg, and S3-compatible storage structure. CPU processing is the baseline. The app probes local services through the System Check page before media work.
