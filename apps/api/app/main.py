"""FastAPI application entry point."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from slowapi.util import get_remote_address

from app.api.auth import router as auth_router
from app.api.jobs import router as jobs_router
from app.api.videos import router as videos_router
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
app.add_middleware(SlowAPIMiddleware)
app.state.limiter = Limiter(key_func=get_remote_address, default_limits=["120/minute"])
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.include_router(auth_router, prefix="/api/v1")
app.include_router(videos_router, prefix="/api/v1")
app.include_router(jobs_router, prefix="/api/v1")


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
