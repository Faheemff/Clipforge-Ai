"""FastAPI application entry point."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings

settings = get_settings()
app = FastAPI(
    title="ClipForge AI API",
    version="0.1.0",
    description="Local-first video clipping and channel growth workspace.",
    docs_url="/api/docs",
    redoc_url=None,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.get("/health", tags=["system"])
async def health() -> dict[str, str]:
    """Container health endpoint."""

    return {"status": "ok", "service": "api"}


@app.get("/api/v1/system/check", tags=["system"])
async def system_check() -> dict[str, object]:
    """Report the configured local services without exposing credentials."""

    return {
        "status": "ready",
        "checks": {
            "api": {"ok": True, "detail": "FastAPI is serving requests."},
            "database": {"ok": False, "detail": "Database probe is not configured yet."},
            "queue": {"ok": False, "detail": "Queue probe is not configured yet."},
            "storage": {"ok": False, "detail": "Storage probe is not configured yet."},
        },
    }
