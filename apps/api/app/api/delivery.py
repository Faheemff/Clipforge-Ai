"""Authenticated direct-file and archive delivery endpoints."""

from __future__ import annotations

import asyncio
import logging
import re
import shutil
import tempfile
from pathlib import Path
from typing import Any
from zipfile import ZIP_STORED, ZipFile

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy import select
from starlette.background import BackgroundTask

from app.api.deps import CurrentUser, SessionDep
from app.core.config import get_settings
from app.db.models import Clip, Job, User
from app.services.storage import download_file

router = APIRouter(tags=["delivery"])
logger = logging.getLogger("clipforge.api.delivery")


def _owned_job(job_id: str, user: User) -> Any:
    return select(Job).where(Job.id == job_id, Job.owner_id == user.id)


def _make_workspace() -> Path:
    root = Path(get_settings().temp_root)
    root.mkdir(parents=True, exist_ok=True)
    return Path(tempfile.mkdtemp(prefix="clipforge-delivery-", dir=root))


def _safe_filename(value: str) -> str:
    name = re.sub(r"[^A-Za-z0-9_-]+", "-", value).strip("-_")[:50]
    return name or "clip"


@router.get("/api/v1/clips/{clip_id}/download")
async def download_clip(clip_id: str, user: CurrentUser, session: SessionDep) -> FileResponse:
    clip = await session.get(Clip, clip_id)
    if clip is None or clip.rendered_object_key is None:
        raise HTTPException(404, "This rendered clip could not be found.")
    job = await session.scalar(_owned_job(clip.job_id, user))
    if job is None:
        raise HTTPException(404, "This rendered clip could not be found.")
    workspace = _make_workspace()
    output = workspace / f"clip-{clip.rank}.mp4"
    try:
        await asyncio.to_thread(download_file, clip.rendered_object_key, output)
    except Exception as exc:
        shutil.rmtree(workspace, ignore_errors=True)
        logger.warning("could not retrieve rendered clip %s from object storage", clip.id)
        raise HTTPException(503, "Clip storage is temporarily unavailable. Try downloading again.") from exc
    return FileResponse(
        output,
        media_type="video/mp4",
        filename=f"clipforge-{_safe_filename(clip.topic)}-{clip.rank:02d}.mp4",
        background=BackgroundTask(shutil.rmtree, workspace, ignore_errors=True),
    )


@router.get("/api/v1/jobs/{job_id}/download.zip")
async def download_job_zip(job_id: str, user: CurrentUser, session: SessionDep) -> FileResponse:
    job = await session.scalar(_owned_job(job_id, user))
    if job is None:
        raise HTTPException(404, "This job could not be found.")
    if job.status != "ready":
        raise HTTPException(409, "Wait for the selected clips to finish rendering before downloading them.")
    clips = list(
        await session.scalars(
            select(Clip)
            .where(
                Clip.job_id == job_id,
                Clip.selected.is_(True),
                Clip.rendered_object_key.is_not(None),
            )
            .order_by(Clip.rank)
        )
    )
    if not clips:
        raise HTTPException(404, "This job has no rendered clips to download.")
    workspace = _make_workspace()
    archive_path = workspace / f"clipforge-{job_id[:8]}.zip"
    try:
        with ZipFile(archive_path, "w", compression=ZIP_STORED) as archive:
            for clip in clips:
                local_path = workspace / f"source-{clip.rank:02d}.mp4"
                await asyncio.to_thread(download_file, str(clip.rendered_object_key), local_path)
                archive.write(local_path, f"{clip.rank:02d}-{_safe_filename(clip.topic)}.mp4")
                local_path.unlink(missing_ok=True)
    except Exception as exc:
        shutil.rmtree(workspace, ignore_errors=True)
        logger.warning("could not create clip archive for job %s", job_id)
        raise HTTPException(503, "Clip storage is temporarily unavailable. Try downloading again.") from exc
    return FileResponse(
        archive_path,
        media_type="application/zip",
        filename=f"clipforge-{job_id[:8]}.zip",
        background=BackgroundTask(shutil.rmtree, workspace, ignore_errors=True),
    )
