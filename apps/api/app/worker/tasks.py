"""Idempotent background media analysis task."""

import asyncio
import json
import logging
import tempfile
import threading
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import uuid4
from zoneinfo import ZoneInfo

from celery import Task
from sqlalchemy import select

from app.core.config import get_settings
from app.db.models import AgentRun, AgentStep, ChannelProfile, Clip, Job, JobEvent, Setting, User
from app.db.session import SessionFactory
from app.services.agents import generate_agent_output
from app.services.analysis import detect_audio_features, detect_scenes, generate_candidates
from app.services.clip_metadata import generate_clip_metadata
from app.services.rendering import render_final_clip, render_proxy
from app.services.scoring import score_candidates
from app.services.storage import delete_object, delete_prefix, download_file, upload_file
from app.services.transcription import transcribe_video
from app.services.youtube import VideoSourceError, canonical_youtube_url, inspect_video
from app.worker.celery_app import celery

logger = logging.getLogger("clipforge.worker")


class DownloadCancelled(Exception):
    """Raised when the owner cancels a source download in progress."""


def _download_video(
    url: str,
    workspace: Path,
    quality: int,
    hdr: bool = False,
    *,
    progress_hook: Callable[[dict[str, Any]], None] | None = None,
    cancel_event: threading.Event | None = None,
) -> Path:
    """Download a source stream to the isolated per-job worker workspace."""

    from yt_dlp import YoutubeDL

    options: dict[str, Any] = {
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
        "noplaylist": True,
        "outtmpl": str(workspace / "source.%(ext)s"),
        "format": (
            f"bestvideo[height<={quality}][dynamic_range!=SDR]+bestaudio/best[height<={quality}][dynamic_range!=SDR]/"
            if hdr
            else ""
        )
        + f"bestvideo[height<={quality}]+bestaudio/best[height<={quality}]/best",
        "merge_output_format": "mkv",
        "socket_timeout": 30,
        "retries": 3,
        "fragment_retries": 5,
        "continuedl": False,
        "nopart": True,
        "concurrent_fragment_downloads": 4,
    }
    if progress_hook is not None:
        options["progress_hooks"] = [progress_hook]
    try:
        with YoutubeDL(options) as downloader:
            downloader.download([canonical_youtube_url(url)])
    except Exception as exc:
        if cancel_event is not None and cancel_event.is_set():
            raise DownloadCancelled from exc
        raise VideoSourceError("download_failed", "The video could not be downloaded from this source.") from exc
    sources = [path for path in workspace.glob("source.*") if path.is_file()]
    if not sources:
        raise RuntimeError("The video download finished without a media file.")
    return max(sources, key=lambda path: path.stat().st_size)


async def _record(
    job_id: str,
    *,
    status: str,
    progress: int,
    message: str,
    step: str,
    details: dict[str, Any] | None = None,
) -> None:
    async with SessionFactory() as session:
        job = await session.get(Job, job_id)
        if job is None or job.status == "cancelled":
            return
        job.status = status
        job.progress = max(job.progress, progress) if status in {"rendering", "failed"} else progress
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


async def _is_cancelled(job_id: str) -> bool:
    async with SessionFactory() as session:
        job = await session.get(Job, job_id)
        return job is None or job.status == "cancelled"


async def _run_video_job(job_id: str) -> None:
    settings = get_settings()
    async with SessionFactory() as session:
        job = await session.get(Job, job_id)
        if job is None or job.status in {"suggestions", "rendering", "ready", "cancelled"}:
            return
        if job.status == "transcribed" and job.source_object_key and job.transcript:
            enqueue_analysis = True
            source_url = job.source_url
            options = dict(job.options)
        else:
            enqueue_analysis = False
            source_url = job.source_url
            options = dict(job.options)
        if enqueue_analysis:
            pass
        else:
            job.status = "metadata"
            job.progress = 5
            job.error_code = None
            job.error_message = None
            await session.commit()

    if enqueue_analysis:
        await asyncio.to_thread(analyze_video_job.delay, job_id)
        return

    settings_path = Path(settings.temp_root)
    await asyncio.to_thread(settings_path.mkdir, parents=True, exist_ok=True)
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
                        details={
                            "max_height": available_height,
                            "hdr_available": metadata.get("hdr_available", False),
                        },
                    )
                )
                await session.commit()

            await _record(
                job_id,
                status="downloading",
                progress=18,
                step="download",
                message="Downloading video to temporary worker storage.",
            )
            target_quality = int(options.get("output_quality") or 1080)
            cancel_event = threading.Event()
            event_loop = asyncio.get_running_loop()
            last_progress = 18

            async def watch_cancellation() -> None:
                while not cancel_event.is_set():
                    if await _is_cancelled(job_id):
                        cancel_event.set()
                        return
                    await asyncio.sleep(2)

            def report_download(update: dict[str, Any]) -> None:
                nonlocal last_progress
                if cancel_event.is_set():
                    raise DownloadCancelled
                if update.get("status") != "downloading":
                    return
                downloaded = update.get("downloaded_bytes")
                total = update.get("total_bytes") or update.get("total_bytes_estimate")
                if not isinstance(downloaded, (int, float)) or not isinstance(total, (int, float)) or total <= 0:
                    return
                percent = max(0, min(100, int(downloaded * 100 / total)))
                progress = 18 + min(10, percent // 10)
                if progress <= last_progress:
                    return
                last_progress = progress
                future = asyncio.run_coroutine_threadsafe(
                    _record(
                        job_id,
                        status="downloading",
                        progress=progress,
                        step="download",
                        message=f"Downloading source video ({percent}%).",
                        details={"percent": percent},
                    ),
                    event_loop,
                )
                try:
                    future.result(timeout=10)
                except Exception:
                    logger.warning("could not record download progress for job %s", job_id)

            cancellation_watcher = asyncio.create_task(watch_cancellation())
            try:
                source_path = await asyncio.to_thread(
                    _download_video,
                    source_url,
                    workspace,
                    target_quality,
                    bool(options.get("hdr", False)),
                    progress_hook=report_download,
                    cancel_event=cancel_event,
                )
            finally:
                cancellation_watcher.cancel()
                try:
                    await cancellation_watcher
                except asyncio.CancelledError:
                    pass
            if await _is_cancelled(job_id):
                return
            await _record(
                job_id,
                status="transcribing",
                progress=28,
                step="transcription",
                message="Extracting audio and preparing word timestamps.",
            )
            transcript = await asyncio.to_thread(
                transcribe_video,
                source_path,
                workspace,
                str(options["language_override"]) if options.get("language_override") else None,
            )
            if await _is_cancelled(job_id):
                return
            source_key = f"sources/{job_id}/source{source_path.suffix.lower()}"
            await asyncio.to_thread(upload_file, source_path, source_key)
            if await _is_cancelled(job_id):
                await asyncio.to_thread(delete_object, source_key)
                return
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
                        details={
                            "language": transcript["language"],
                            "word_count": len(transcript["words"]),
                        },
                    )
                )
                await session.commit()
            await asyncio.to_thread(analyze_video_job.delay, job_id)
    except DownloadCancelled:
        logger.info("video job %s download stopped after cancellation", job_id)
        return
    except VideoSourceError as exc:
        logger.warning("video job %s failed at source step %s", job_id, exc.code)
        if exc.code == "rate_limited":
            raise ConnectionError("YouTube temporarily rate limited this request.") from exc
        await _record(
            job_id,
            status="failed",
            progress=0,
            step=exc.code,
            message=exc.message,
            details={"code": exc.code},
        )
        async with SessionFactory() as session:
            job = await session.get(Job, job_id)
            if job is not None:
                job.error_code = exc.code
                job.error_message = exc.message
                await session.commit()
    except Exception as exc:
        logger.exception("video job %s failed during media analysis", job_id)
        message = (
            str(exc)
            if isinstance(exc, RuntimeError)
            else "Transcription failed because the local audio decoder is incompatible. Rebuild the worker and retry."
            if isinstance(exc, TypeError) and "metadata_errors" in str(exc)
            else "Media processing failed. Check the system requirements and retry."
        )
        await _record(job_id, status="failed", progress=0, step="processing_error", message=message)
        async with SessionFactory() as session:
            job = await session.get(Job, job_id)
            if job is not None:
                job.error_code = "processing_error"
                job.error_message = message
                await session.commit()


@celery.task(bind=True, name="clipforge.process_video", max_retries=3, default_retry_delay=20)  # type: ignore[untyped-decorator]
def process_video_job(task: Task, job_id: str) -> None:
    """Run metadata, download, and transcription, cleaning source files on exit."""

    try:
        asyncio.run(_run_video_job(job_id))
    except (ConnectionError, TimeoutError) as exc:
        if task.request.retries < 3:
            asyncio.run(
                _record(
                    job_id,
                    status="retrying",
                    progress=5,
                    step="retry",
                    message="The source request was temporarily interrupted. Retrying automatically.",
                )
            )
            raise task.retry(exc=exc, countdown=min(60, 10 * (2**task.request.retries))) from exc
        asyncio.run(
            _record(
                job_id,
                status="failed",
                progress=0,
                step="rate_limited",
                message="YouTube is temporarily limiting requests. Wait a few minutes and retry.",
                details={"code": "rate_limited"},
            )
        )


async def _run_analysis_job(job_id: str) -> None:
    settings = get_settings()
    async with SessionFactory() as session:
        job = await session.get(Job, job_id)
        if job is None or job.status in {"suggestions", "rendering", "ready", "cancelled"}:
            return
        if not job.source_object_key:
            raise RuntimeError("Temporary source storage is unavailable. Retry the video analysis.")
        source_key = job.source_object_key
        owner_id = job.owner_id
        words = list(job.transcript)
        options = dict(job.options)
        duration = float(job.duration_seconds or 0)
        job.status = "analyzing"
        job.progress = 52
        job.error_code = None
        job.error_message = None
        await session.commit()

    temp_root = Path(settings.temp_root)
    await asyncio.to_thread(temp_root.mkdir, parents=True, exist_ok=True)
    uploaded_previews: list[str] = []
    try:
        with tempfile.TemporaryDirectory(prefix=f"clipforge-analysis-{job_id[:8]}-", dir=temp_root) as workspace_name:
            workspace = Path(workspace_name)
            source_path = workspace / f"source{Path(source_key).suffix or '.mkv'}"
            await asyncio.to_thread(download_file, source_key, source_path)
            if await _is_cancelled(job_id):
                return
            await _record(
                job_id,
                status="analyzing",
                progress=55,
                step="scenes",
                message="Detecting scene changes and audio moments.",
            )
            scenes, audio_features = await asyncio.gather(
                asyncio.to_thread(detect_scenes, source_path),
                asyncio.to_thread(detect_audio_features, source_path, workspace),
            )
            if await _is_cancelled(job_id):
                return
            pause_count = sum(
                1
                for previous, current in zip(words, words[1:], strict=False)
                if float(current.get("start", 0)) - float(previous.get("end", 0)) >= 0.8
            )
            laugh_count = sum(
                1
                for word in words
                if any(token in str(word.get("text", "")).lower() for token in ("haha", "ha-ha", "laugh"))
            )
            candidates = generate_candidates(
                words,
                clip_length=int(options.get("clip_length_seconds", 30)),
                max_clips=int(options.get("max_clips", 8)),
                scene_changes=scenes,
                energy_peaks=[float(value) for value in audio_features["energy_peaks"]],
                silences=audio_features["silences"],
            )
            candidates = await score_candidates(candidates, owner_id=owner_id)
            candidates = [
                candidate
                for candidate in candidates
                if 0 <= float(candidate["start"]) < float(candidate["end"]) <= duration + 0.01
            ]
            await _record(
                job_id,
                status="analyzing",
                progress=64,
                step="scoring",
                message="Ranking self-contained moments and preparing previews.",
                details={
                    "scene_count": len(scenes),
                    "energy_peak_count": len(audio_features["energy_peaks"]),
                    "silence_count": len(audio_features["silences"]),
                    "pause_count": pause_count,
                    "transcript_laughter_markers": laugh_count,
                },
            )
            clip_rows: list[Clip] = []
            for rank, candidate in enumerate(candidates, start=1):
                if await _is_cancelled(job_id):
                    for preview_key in uploaded_previews:
                        await asyncio.to_thread(delete_object, preview_key)
                    return
                clip_id = str(uuid4())
                preview_key = f"previews/{job_id}/{clip_id}.mp4"
                local_preview = workspace / f"preview-{rank:02d}.mp4"
                await asyncio.to_thread(
                    render_proxy,
                    source_path,
                    local_preview,
                    start_seconds=float(candidate["start"]),
                    end_seconds=float(candidate["end"]),
                    aspect_ratio=str(options.get("aspect_ratio", "9:16")),
                    auto_reframe=bool(options.get("auto_reframe", True)),
                )
                await asyncio.to_thread(upload_file, local_preview, preview_key)
                uploaded_previews.append(preview_key)
                clip_rows.append(
                    Clip(
                        id=clip_id,
                        job_id=job_id,
                        rank=rank,
                        start_seconds=float(candidate["start"]),
                        end_seconds=float(candidate["end"]),
                        source_start_seconds=float(candidate["start"]),
                        source_end_seconds=float(candidate["end"]),
                        score=int(candidate["virality_score"]),
                        reason=str(candidate["reason"]),
                        hook_line=str(candidate["hook_line"]),
                        topic=str(candidate["topic"]),
                        selected=False,
                        preview_object_key=preview_key,
                        metadata_json={
                            "transcript": str(candidate["transcript"]),
                            "sentence_count": candidate["sentence_count"],
                        },
                    )
                )
            async with SessionFactory() as session:
                job = await session.get(Job, job_id)
                if job is None or job.status == "cancelled":
                    for preview_key in uploaded_previews:
                        await asyncio.to_thread(delete_object, preview_key)
                    return
                job.status = "suggestions"
                job.progress = 72
                job.eta_seconds = None
                job.error_code = None
                job.error_message = None
                session.add_all(clip_rows)
                session.add(
                    JobEvent(
                        id=str(uuid4()),
                        job_id=job_id,
                        step="suggestions",
                        status="completed",
                        progress=72,
                        message=f"Found {len(clip_rows)} clip suggestions. Review and choose what to render.",
                        details={
                            "clip_count": len(clip_rows),
                            "scene_count": len(scenes),
                            "pause_count": pause_count,
                            "transcript_laughter_markers": laugh_count,
                        },
                    )
                )
                await session.commit()
    except Exception as exc:
        logger.exception("video job %s failed during moment analysis", job_id)
        for preview_key in uploaded_previews:
            try:
                await asyncio.to_thread(delete_object, preview_key)
            except Exception:
                logger.warning("could not remove orphan preview for job %s", job_id)
        message = (
            str(exc)
            if isinstance(exc, RuntimeError)
            else "Moment analysis failed. Check the system requirements and retry."
        )
        await _record(job_id, status="failed", progress=0, step="analysis_error", message=message)
        async with SessionFactory() as session:
            job = await session.get(Job, job_id)
            if job is not None:
                job.error_code = "analysis_error"
                job.error_message = message
                await session.commit()


@celery.task(name="clipforge.analyze_video", max_retries=3, default_retry_delay=20)  # type: ignore[untyped-decorator]
def analyze_video_job(job_id: str) -> None:
    """Analyze transcript/video features and create previews without final renders."""

    asyncio.run(_run_analysis_job(job_id))


async def _run_render_job(job_id: str) -> None:
    settings = get_settings()
    async with SessionFactory() as session:
        job = await session.get(Job, job_id)
        if job is None or job.status in {"ready", "cancelled"}:
            return
        source_key = job.source_object_key
        owner_id = job.owner_id
        if not source_key:
            raise RuntimeError("The temporary source is no longer available. Retry source analysis first.")
        selected_clips = list(
            await session.scalars(
                select(Clip).where(Clip.job_id == job_id, Clip.selected.is_(True)).order_by(Clip.rank)
            )
        )
        if not selected_clips:
            job.status = "failed"
            job.error_code = "no_clips_selected"
            job.error_message = "Select at least one suggested clip before rendering."
            await session.commit()
            return
        transcript = list(job.transcript)
        options = dict(job.options)
        job.status = "rendering"
        job.progress = 74
        job.error_code = None
        job.error_message = None
        await session.commit()

    temp_root = Path(settings.temp_root)
    await asyncio.to_thread(temp_root.mkdir, parents=True, exist_ok=True)
    uploaded_outputs: list[tuple[str, str]] = []
    semaphore = asyncio.Semaphore(settings.render_concurrency)
    try:
        with tempfile.TemporaryDirectory(prefix=f"clipforge-render-{job_id[:8]}-", dir=temp_root) as workspace_name:
            workspace = Path(workspace_name)
            source_path = workspace / f"source{Path(source_key).suffix or '.mkv'}"
            await asyncio.to_thread(download_file, source_key, source_path)
            if await _is_cancelled(job_id):
                return

            async def render_one(clip: Clip) -> None:
                async with semaphore:
                    if await _is_cancelled(job_id):
                        return
                    local_path = workspace / f"render-{clip.rank:02d}.mp4"
                    width, height, encoder = await asyncio.to_thread(
                        render_final_clip,
                        source_path,
                        local_path,
                        workspace,
                        start_seconds=clip.start_seconds,
                        end_seconds=clip.end_seconds,
                        options=options,
                        transcript=transcript,
                    )
                    metadata = await generate_clip_metadata(
                        topic=clip.topic,
                        hook=clip.hook_line,
                        transcript=str(clip.metadata_json.get("transcript", "")),
                        niche_hint=str(options.get("niche_hint", "")),
                        owner_id=owner_id,
                    )
                    object_key = f"clips/{job_id}/{clip.id}.mp4"
                    await asyncio.to_thread(upload_file, local_path, object_key)
                    if await _is_cancelled(job_id):
                        await asyncio.to_thread(delete_object, object_key)
                        return
                    uploaded_outputs.append((clip.id, object_key))
                    async with SessionFactory() as session:
                        stored_clip = await session.get(Clip, clip.id)
                        if stored_clip is None:
                            await asyncio.to_thread(delete_object, object_key)
                            return
                        stored_clip.rendered_object_key = object_key
                        stored_clip.metadata_json = {
                            **stored_clip.metadata_json,
                            **metadata,
                            "render": {"width": width, "height": height, "encoder": encoder},
                        }
                        await session.commit()
                    completed_count = len(uploaded_outputs)
                    next_progress = min(98, 74 + int(24 * completed_count / len(selected_clips)))
                    await _record(
                        job_id,
                        status="rendering",
                        progress=next_progress,
                        step="render",
                        message=f"Rendered clip {clip.rank} of {len(selected_clips)}.",
                        details={"clip_rank": clip.rank, "clip_count": len(selected_clips)},
                    )

            await asyncio.gather(*(render_one(clip) for clip in selected_clips))
            if await _is_cancelled(job_id):
                for _clip_id, object_key in uploaded_outputs:
                    await asyncio.to_thread(delete_object, object_key)
                return
            if len(uploaded_outputs) != len(selected_clips):
                raise RuntimeError("One or more selected clips could not be rendered.")
            async with SessionFactory() as session:
                job = await session.get(Job, job_id)
                if job is None or job.status == "cancelled":
                    for _clip_id, object_key in uploaded_outputs:
                        await asyncio.to_thread(delete_object, object_key)
                    return
                job.status = "ready"
                job.progress = 100
                job.eta_seconds = 0
                job.error_code = None
                job.error_message = None
                retention_setting = await session.scalar(
                    select(Setting).where(
                        Setting.owner_id == job.owner_id,
                        Setting.key == "preferences",
                    )
                )
                try:
                    retention_days = (
                        int(json.loads(retention_setting.value).get("retention_days", settings.retention_days))
                        if retention_setting
                        else settings.retention_days
                    )
                except (json.JSONDecodeError, TypeError, ValueError):
                    retention_days = settings.retention_days
                job.retention_until = datetime.now(UTC) + timedelta(days=max(1, min(retention_days, 365)))
                session.add(
                    JobEvent(
                        id=str(uuid4()),
                        job_id=job_id,
                        step="delivery",
                        status="completed",
                        progress=100,
                        message=f"{len(selected_clips)} selected clips are ready to download.",
                        details={"clip_count": len(selected_clips)},
                    )
                )
                await session.commit()
            try:
                await asyncio.to_thread(delete_object, source_key)
                async with SessionFactory() as session:
                    job = await session.get(Job, job_id)
                    if job is not None:
                        job.source_object_key = None
                        await session.commit()
            except Exception:
                logger.warning("could not immediately delete the source object for completed job %s", job_id)
    except Exception as exc:
        logger.exception("video job %s failed during clip rendering", job_id)
        for _clip_id, object_key in uploaded_outputs:
            try:
                await asyncio.to_thread(delete_object, object_key)
            except Exception:
                logger.warning("could not remove a partial clip for failed job %s", job_id)
        async with SessionFactory() as session:
            for clip_id, _object_key in uploaded_outputs:
                stored_clip = await session.get(Clip, clip_id)
                if stored_clip is not None:
                    stored_clip.rendered_object_key = None
            job = await session.get(Job, job_id)
            if job is not None and job.status != "cancelled":
                job.status = "failed"
                job.error_code = "render_error"
                job.error_message = (
                    str(exc)
                    if isinstance(exc, RuntimeError)
                    else "Clip rendering failed. Check the system requirements and retry."
                )
                session.add(
                    JobEvent(
                        id=str(uuid4()),
                        job_id=job_id,
                        step="render_error",
                        status="failed",
                        progress=job.progress,
                        message=job.error_message,
                        details={"code": "render_error"},
                    )
                )
                await session.commit()


@celery.task(name="clipforge.render_selected", max_retries=2, default_retry_delay=20)  # type: ignore[untyped-decorator]
def render_selected_clips(job_id: str) -> None:
    """Render selected clips in parallel, deliver outputs, and clean the source."""

    asyncio.run(_run_render_job(job_id))


@celery.task(name="clipforge.healthcheck")  # type: ignore[untyped-decorator]
def healthcheck() -> str:
    """A simple queue smoke task used by system diagnostics."""

    return "ok"


@celery.task(name="app.worker.tasks.generate_daily_plans", ignore_result=True)  # type: ignore[untyped-decorator]
def generate_daily_plans() -> int:
    """Create one persisted daily content plan for every local channel."""

    return asyncio.run(_generate_daily_plans())


async def _generate_daily_plans() -> int:
    local_date = datetime.now(ZoneInfo("Asia/Karachi")).date().isoformat()
    async with SessionFactory() as session:
        users = list(await session.scalars(select(User).where(User.active.is_(True))))
    generated = 0
    for user in users:
        async with SessionFactory() as session:
            existing = await session.scalar(
                select(AgentRun)
                .where(
                    AgentRun.owner_id == user.id,
                    AgentRun.agent_type == "planner",
                    AgentRun.status == "completed",
                )
                .order_by(AgentRun.started_at.desc())
            )
            if existing and existing.input_json.get("today") == local_date:
                continue
            profile = await session.scalar(select(ChannelProfile).where(ChannelProfile.owner_id == user.id))
            payload: dict[str, object] = {
                "niche": profile.niche if profile else "",
                "goals": profile.goals if profile else {},
                "stats": profile.stats if profile else {},
                "today": local_date,
            }
            run = AgentRun(
                id=str(uuid4()),
                owner_id=user.id,
                agent_type="planner",
                input_json=payload,
                result_json={},
                status="running",
            )
            session.add(run)
            await session.commit()
            try:
                memory_rows = await session.scalars(
                    select(AgentRun)
                    .where(AgentRun.owner_id == user.id, AgentRun.status == "completed")
                    .order_by(AgentRun.started_at.desc())
                    .limit(5)
                )
                memory = [
                    {"agent_type": item.agent_type, "summary": item.result_json.get("summary", "")}
                    for item in reversed(list(memory_rows))
                ]
                result, provider_path = await generate_agent_output("planner", payload, owner_id=user.id, memory=memory)
                run.result_json = {**result, "provider_path": provider_path}
                run.status = "completed"
                run.finished_at = datetime.now(UTC)
                session.add_all(
                    [
                        AgentStep(
                            id=str(uuid4()),
                            run_id=run.id,
                            order_index=0,
                            tool_name="scheduled_daily_trigger",
                            input_json={"date": local_date},
                            output_json={"ok": True},
                        ),
                        AgentStep(
                            id=str(uuid4()),
                            run_id=run.id,
                            order_index=1,
                            tool_name="generate_structured_content",
                            input_json={"provider": provider_path},
                            output_json={"suggestion_count": len(result.get("suggestions", []))},
                        ),
                    ]
                )
                await session.commit()
                generated += 1
            except Exception as exc:
                run.status = "failed"
                run.error_summary = "The scheduled daily plan could not be generated."
                run.finished_at = datetime.now(UTC)
                session.add(
                    AgentStep(
                        id=str(uuid4()),
                        run_id=run.id,
                        order_index=0,
                        tool_name="scheduled_plan_error",
                        input_json={},
                        output_json={"error_type": type(exc).__name__},
                    )
                )
                await session.commit()
                logger.exception("daily planner failed for local user %s", user.id)
    return generated


@celery.task(name="app.worker.tasks.cleanup_expired_assets", ignore_result=True)  # type: ignore[untyped-decorator]
def cleanup_expired_assets() -> int:
    """Delete rendered media and previews after each job's configured retention."""

    return asyncio.run(_cleanup_expired_assets())


async def _cleanup_expired_assets() -> int:
    now = datetime.now(UTC)
    async with SessionFactory() as session:
        jobs = list(await session.scalars(select(Job).where(Job.status == "ready", Job.retention_until <= now)))
    expired = 0
    for job in jobs:
        try:
            await asyncio.to_thread(delete_prefix, f"clips/{job.id}/")
            await asyncio.to_thread(delete_prefix, f"previews/{job.id}/")
            if job.source_object_key:
                await asyncio.to_thread(delete_object, job.source_object_key)
        except Exception:
            logger.exception("retention cleanup failed for job %s", job.id)
            continue
        async with SessionFactory() as session:
            stored = await session.get(Job, job.id)
            if stored is None or stored.status != "ready":
                continue
            stored.status = "expired"
            stored.progress = 100
            stored.source_object_key = None
            clips = list(await session.scalars(select(Clip).where(Clip.job_id == job.id)))
            for clip in clips:
                clip.preview_object_key = None
                clip.rendered_object_key = None
            session.add(
                JobEvent(
                    id=str(uuid4()),
                    job_id=job.id,
                    step="retention",
                    status="completed",
                    progress=100,
                    message="Rendered files expired and were removed from storage.",
                    details={"retention_cleanup": True},
                )
            )
            await session.commit()
            expired += 1
    return expired
