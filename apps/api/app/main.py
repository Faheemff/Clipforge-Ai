"""FastAPI application entry point."""

import asyncio
import shutil
import subprocess
from pathlib import Path
from typing import Any, cast

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from redis.asyncio import Redis
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from slowapi.util import get_remote_address
from sqlalchemy import text

from app.api.agents import router as agents_router
from app.api.auth import router as auth_router
from app.api.delivery import router as delivery_router
from app.api.deps import CurrentUser
from app.api.jobs import router as jobs_router
from app.api.settings import router as settings_router
from app.api.videos import router as videos_router
from app.core.config import get_settings
from app.db.session import engine
from app.services.llm import LLMClient
from app.services.storage import storage_usage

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
app.add_exception_handler(RateLimitExceeded, cast(Any, _rate_limit_exceeded_handler))
app.include_router(auth_router, prefix="/api/v1")
app.include_router(agents_router, prefix="/api/v1")
app.include_router(videos_router, prefix="/api/v1")
app.include_router(jobs_router, prefix="/api/v1")
app.include_router(settings_router, prefix="/api/v1")
app.include_router(delivery_router)


@app.get("/health", tags=["system"])
async def health() -> dict[str, str]:
    """Container health endpoint."""

    return {"status": "ok", "service": "api"}


@app.get("/api/v1/system/check", tags=["system"])
async def system_check(user: CurrentUser) -> dict[str, object]:
    """Probe dependencies and report storage/disk use without returning credentials."""

    checks: dict[str, dict[str, object]] = {"api": {"ok": True, "detail": "FastAPI is serving requests."}}
    try:
        async with engine.connect() as connection:
            await connection.execute(text("SELECT 1"))
        checks["database"] = {"ok": True, "detail": "Database connection succeeded."}
    except Exception:
        checks["database"] = {
            "ok": False,
            "detail": "Database is unavailable. Check DATABASE_URL and start PostgreSQL.",
        }

    redis_client = Redis.from_url(get_settings().redis_url, socket_connect_timeout=2, socket_timeout=2)
    try:
        await redis_client.ping()
        checks["queue"] = {"ok": True, "detail": "Redis queue connection succeeded."}
    except Exception:
        checks["queue"] = {"ok": False, "detail": "Redis is unavailable. Start the queue service and retry."}
    finally:
        await redis_client.aclose()

    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg:
        try:
            version = await asyncio.to_thread(
                subprocess.run, [ffmpeg, "-version"], capture_output=True, text=True, timeout=5, check=False
            )
            checks["ffmpeg"] = {
                "ok": version.returncode == 0,
                "detail": version.stdout.splitlines()[0] if version.stdout else "FFmpeg did not report a version.",
            }
        except (OSError, subprocess.TimeoutExpired):
            checks["ffmpeg"] = {"ok": False, "detail": "FFmpeg could not be started."}
    else:
        checks["ffmpeg"] = {"ok": False, "detail": "FFmpeg is missing from the API image."}

    try:
        usage = await asyncio.to_thread(storage_usage)
        checks["storage"] = {
            "ok": True,
            "detail": f"Private object storage is ready ({usage['objects']} objects).",
            **usage,
        }
    except Exception:
        checks["storage"] = {
            "ok": False,
            "detail": "Private object storage is unavailable. Check RustFS or S3 settings.",
        }

    temp_root = Path(get_settings().temp_root)
    try:
        await asyncio.to_thread(temp_root.mkdir, parents=True, exist_ok=True)
        disk = await asyncio.to_thread(shutil.disk_usage, temp_root)
        checks["disk"] = {
            "ok": disk.free > 1024 * 1024 * 1024,
            "detail": f"Temporary workspace has {disk.free // (1024**3)} GB free.",
            "free_bytes": disk.free,
            "used_bytes": disk.used,
            "total_bytes": disk.total,
        }
    except OSError:
        checks["disk"] = {"ok": False, "detail": "The worker temporary workspace is unavailable."}

    llm_configured = await LLMClient(owner_id=user.id).is_configured()
    checks["llm"] = {
        "ok": llm_configured,
        "optional": True,
        "detail": "A text provider is configured."
        if llm_configured
        else "No text provider is configured; local generation remains available.",
    }
    required = [key for key, value in checks.items() if not value.get("optional")]
    ready = all(bool(checks[key].get("ok")) for key in required)
    return {"status": "ready" if ready else "degraded", "checks": checks}
