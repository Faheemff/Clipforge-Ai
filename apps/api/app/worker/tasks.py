"""Idempotent background media analysis task."""

import asyncio
import logging
import tempfile
from pathlib import Path
from typing import Any
from uuid import uuid4

from sqlalchemy import select

from app.core.config import get_settings
from app.db.models import Job, JobEvent
from app.db.session import SessionFactory
from app.services.transcription import transcribe_video
from app.services.storage import upload_file
from app.services.youtube import VideoSourceError, canonical_youtube_url, inspect_video
from app.worker.celery_app import celery

logger = logging.getLogger("clipforge.worker")


def _download_video(url: str, workspace: Path, quality: int) -> Path:
    """Download a source stream to the isolated per-job worker workspace."""

    from yt_dlp import YoutubeDL

    options: dict[str, Any] = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "outtmpl": str(workspace / "source.%(ext)s"),
        "format": f"bestvideo[height<={quality}]+bestaudio/best[height<={quality}]/best",
        "merge_output_format": "mkv",
        "socket_timeout": 30,
        "retries": 3,
        "fragment_retries": 5,
        "continuedl": False,
        "nopart": True,
    }
    try:
        with YoutubeDL(options) as downloader:
            downloader.download([canonical_youtube_url(url)])
    except Exception as exc:
        raise VideoSourceError("download_failed", "The video could not be downloaded from this source.") from exc
    sources = [path for path in workspace.glob("source.*") if path.is_file()]
    if not sources:
        raise RuntimeError("The video download finished without a media file.")
    return max(sources, key=lambda path: path.stat().st_size)


async def _record(job_id: str, *, status: str, progress: int, message: str, step: str, details: dict[str, Any] | None = None) -> None:
    async with SessionFactory() as session:
        job = await session.get(Job, job_id)
        if job is None:
            return
        job.status = status
        job.progress = progress
        session.add(
            JobEvent(
                id=str(uuid4()),
                job_id=job_id,
                step=step,
                status=status,
                progress=progress,
                message=message,
                details=details or {},
            )
        )
        await session.commit()


async def _run_video_job(job_id: str) -> None:
    settings = get_settings()
    async with SessionFactory() as session:
        job = await session.get(Job, job_id)
        if job is None or job.status in {"transcribed", "suggestions", "rendering", "ready", "cancelled"}:
            return
        job.status = "metadata"
        job.progress = 5
        await session.commit()
        source_url = job.source_url
        options = dict(job.options)

    settings_path = Path(settings.temp_root)
    settings_path.mkdir(parents=True, exist_ok=True)
    try:
        with tempfile.TemporaryDirectory(prefix=f"clipforge-{job_id[:8]}-", dir=settings_path) as workspace_name:
            workspace = Path(workspace_name)
            metadata = await asyncio.to_thread(inspect_video, source_url)
            async with SessionFactory() as session:
                job = await session.get(Job, job_id)
                if job is None:
                    return
                job.title = str(metadata["title"])
                job.channel = str(metadata["channel"])
                job.duration_seconds = float(metadata["duration_seconds"])
                job.thumbnail_url = metadata.get("thumbnail_url")
                options["source_max_height"] = metadata.get("max_height")
                options["source_hdr_available"] = metadata.get("hdr_available", False)
                options["source_formats"] = metadata.get("available_heights", [])
                requested_quality = int(options.get("quality", 1080))
                available_height = metadata.get("max_height")
                options["output_quality"] = min(requested_quality, int(available_height)) if available_height else None
                if options.get("hdr") and not metadata.get("hdr_available"):
                    options["hdr"] = False
                job.options = options
                job.status = "downloading"
                job.progress = 12
                session.add(
                    JobEvent(
                        id=str(uuid4()),
                        job_id=job_id,
                        step="metadata",
                        status="completed",
                        progress=12,
                        message="Video details and available source formats were checked.",
                        details={"max_height": available_height, "hdr_available": metadata.get("hdr_available", False)},
                    )
                )
                await session.commit()

            await _record(job_id, status="downloading", progress=18, step="download", message="Downloading video to temporary worker storage.")
            target_quality = int(options.get("output_quality") or 1080)
            source_path = await asyncio.to_thread(_download_video, source_url, workspace, target_quality)
            await _record(job_id, status="transcribing", progress=28, step="transcription", message="Extracting audio and preparing word timestamps.")
            transcript = await asyncio.to_thread(
                transcribe_video,
                source_path,
                workspace,
                str(options["language_override"]) if options.get("language_override") else None,
            )
            source_key = f"sources/{job_id}/source{source_path.suffix.lower()}"
            await asyncio.to_thread(upload_file, source_path, source_key)
            async with SessionFactory() as session:
                job = await session.get(Job, job_id)
                if job is None:
                    return
                options = dict(job.options)
                options["detected_language"] = transcript["language"]
                options["transcription_chunks"] = transcript["chunk_count"]
                job.options = options
                job.transcript = transcript["words"]
                job.source_object_key = source_key
                job.status = "transcribed"
                job.progress = 50
                session.add(
                    JobEvent(
                        id=str(uuid4()),
                        job_id=job_id,
                        step="transcription",
                        status="completed",
                        progress=50,
                        message="Audio transcription is ready for moment analysis.",
                        details={"language": transcript["language"], "word_count": len(transcript["words"])},
                    )
                )
                await session.commit()
    except VideoSourceError as exc:
        logger.warning("video job %s failed at source step %s", job_id, exc.code)
        await _record(job_id, status="failed", progress=0, step=exc.code, message=exc.message, details={"code": exc.code})
        async with SessionFactory() as session:
            job = await session.get(Job, job_id)
            if job is not None:
                job.error_code = exc.code
                job.error_message = exc.message
                await session.commit()
    except Exception as exc:
        logger.exception("video job %s failed during media analysis", job_id)
        message = str(exc) if isinstance(exc, RuntimeError) else "Media processing failed. Check the system requirements and retry."
        await _record(job_id, status="failed", progress=0, step="processing_error", message=message)
        async with SessionFactory() as session:
            job = await session.get(Job, job_id)
            if job is not None:
                job.error_code = "processing_error"
                job.error_message = message
                await session.commit()


@celery.task(bind=True, name="clipforge.process_video", max_retries=3, default_retry_delay=20)
def process_video_job(_task: object, job_id: str) -> None:
    """Run metadata, download, and transcription, cleaning source files on exit."""

    asyncio.run(_run_video_job(job_id))


@celery.task(name="clipforge.healthcheck")
def healthcheck() -> str:
    """A simple queue smoke task used by system diagnostics."""

    return "ok"
