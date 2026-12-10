# API

FastAPI generates the OpenAPI schema at `/openapi.json` and interactive documentation at `/api/docs`. The API is versioned under `/api/v1`. This reference is expanded alongside implementation phases.

## Initial endpoints

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Container liveness check |
| GET | `/api/v1/system/check` | Dependency readiness and setup diagnostics |

The local application listens on `http://localhost:8000` by default.
