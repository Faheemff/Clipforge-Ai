"""Consent-gated clip job lifecycle endpoints."""

import asyncio
import logging
from typing import Any, cast
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Query, Response, status
from sqlalchemy import func, select

from app.api.deps import CurrentUser, SessionDep
from app.db.models import Clip, Job, JobEvent, User
from app.schemas.clips import ClipEditRequest, ClipResponse
from app.schemas.video import JobCreate, JobEventResponse, JobResponse
from app.services.analysis import snap_to_sentence_boundaries
from app.services.storage import delete_prefix, presigned_download_url
from app.worker.celery_app import celery
from app.worker.tasks import analyze_video_job, process_video_job, render_selected_clips

router = APIRouter(prefix="/jobs", tags=["jobs"])
logger = logging.getLogger("clipforge.api.jobs")


def _owned_job_query(job_id: str, user: User) -> Any:
    return select(Job).where(Job.id == job_id, Job.owner_id == user.id)


@router.post("", response_model=JobResponse, status_code=status.HTTP_202_ACCEPTED)
async def create_job(payload: JobCreate, user: CurrentUser, session: SessionDep) -> Job:
    """Persist consent before enqueuing analysis work."""

    if not payload.consent:
        raise HTTPException(400, "Confirm that you own this video or have permission before processing it.")
    job_id = str(uuid4())
    job = Job(
        id=job_id,
        owner_id=user.id,
        source_url=payload.source_url,
        options=payload.options.model_dump(mode="json"),
        consent=True,
        status="queued",
        progress=0,
    )
    session.add(job)
    session.add(
        JobEvent(
            id=str(uuid4()),
            job_id=job_id,
            step="queued",
            status="queued",
            progress=0,
            message="Your video is in the processing queue.",
            details={"consent_recorded": True},
        )
    )
    await session.commit()
    await session.refresh(job)
    try:
        task = await asyncio.to_thread(process_video_job.delay, job_id)
    except Exception as exc:
        job.status = "failed"
        job.error_code = "queue_unavailable"
        job.error_message = "The processing queue is unavailable. Start the worker services and retry this job."
        await session.commit()
        raise HTTPException(503, job.error_message) from exc
    job.task_id = task.id
    await session.commit()
    await session.refresh(job)
    return job


@router.get("", response_model=list[JobResponse])
async def list_jobs(
    user: CurrentUser,
    session: SessionDep,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> list[Job]:
    result = await session.scalars(
        select(Job).where(Job.owner_id == user.id).order_by(Job.created_at.desc()).limit(limit).offset(offset)
    )
    return list(result)


@router.get("/{job_id}", response_model=JobResponse)
async def get_job(job_id: str, user: CurrentUser, session: SessionDep) -> Job:
    job = cast(Job | None, await session.scalar(_owned_job_query(job_id, user)))
    if job is None:
        raise HTTPException(404, "This job could not be found.")
    return job


@router.get("/{job_id}/events", response_model=list[JobEventResponse])
async def get_job_events(job_id: str, user: CurrentUser, session: SessionDep) -> list[JobEvent]:
    job = cast(Job | None, await session.scalar(_owned_job_query(job_id, user)))
    if job is None:
        raise HTTPException(404, "This job could not be found.")
    events = await session.scalars(select(JobEvent).where(JobEvent.job_id == job_id).order_by(JobEvent.created_at))
    return list(events)


def _clip_payload(clip: Clip) -> ClipResponse:
    preview_url = (
        presigned_download_url(clip.preview_object_key, f"clip-{clip.rank}-preview.mp4")
        if clip.preview_object_key
        else None
    )
    rendered_url = (
        presigned_download_url(clip.rendered_object_key, f"clip-{clip.rank}.mp4") if clip.rendered_object_key else None
    )
    return ClipResponse(
        id=clip.id,
        rank=clip.rank,
        start_seconds=clip.start_seconds,
        end_seconds=clip.end_seconds,
        source_start_seconds=clip.source_start_seconds,
        source_end_seconds=clip.source_end_seconds,
        score=clip.score,
        reason=clip.reason,
        hook_line=clip.hook_line,
        topic=clip.topic,
        selected=clip.selected,
        preview_url=preview_url,
        rendered_url=rendered_url,
        metadata_json=clip.metadata_json,
    )


@router.get("/{job_id}/clips", response_model=list[ClipResponse])
async def list_clips(job_id: str, user: CurrentUser, session: SessionDep) -> list[ClipResponse]:
    job = cast(Job | None, await session.scalar(_owned_job_query(job_id, user)))
    if job is None:
        raise HTTPException(404, "This job could not be found.")
    result = await session.scalars(select(Clip).where(Clip.job_id == job_id).order_by(Clip.rank))
    return [_clip_payload(clip) for clip in result]


@router.patch("/{job_id}/clips", response_model=list[ClipResponse])
async def update_clips(
    job_id: str,
    payload: ClipEditRequest,
    user: CurrentUser,
    session: SessionDep,
) -> list[ClipResponse]:
    job = cast(Job | None, await session.scalar(_owned_job_query(job_id, user)))
    if job is None:
        raise HTTPException(404, "This job could not be found.")
    if job.status not in {"suggestions", "rendering", "ready"}:
        raise HTTPException(409, "Clip suggestions are not ready to edit.")
    if len({item.id for item in payload.clips}) != len(payload.clips):
        raise HTTPException(422, "Each clip can only be listed once.")
    result = await session.scalars(select(Clip).where(Clip.job_id == job_id).order_by(Clip.rank))
    existing = list(result)
    by_id = {clip.id: clip for clip in existing}
    selected_count = sum(1 for item in payload.clips if item.selected)
    if selected_count > int(job.options.get("max_clips", 20)):
        raise HTTPException(422, "The selected clip count is above this job's limit.")

    for edit in payload.clips:
        clip = by_id.get(edit.id)
        if clip is None:
            raise HTTPException(404, "One of the clips does not belong to this job.")
        start, end = snap_to_sentence_boundaries(edit.start_seconds, edit.end_seconds, list(job.transcript))
        if end <= start or end - start < 5:
            raise HTTPException(422, "The edited range is too short after snapping to sentence boundaries.")
        if end - start > 180 or (job.duration_seconds and end > job.duration_seconds):
            raise HTTPException(422, "The edited range exceeds the supported source duration.")
        clip.start_seconds = start
        clip.end_seconds = end
        clip.selected = edit.selected
    session.add(
        JobEvent(
            id=str(uuid4()),
            job_id=job_id,
            step="selection",
            status="updated",
            progress=job.progress,
            message=f"Saved {selected_count} selected clips and their sentence-aligned cut points.",
            details={"selected_count": selected_count},
        )
    )
    await session.commit()
    for clip in existing:
        await session.refresh(clip)
    return [_clip_payload(clip) for clip in existing]


@router.post("/{job_id}/retry", response_model=JobResponse, status_code=status.HTTP_202_ACCEPTED)
async def retry_job(job_id: str, user: CurrentUser, session: SessionDep) -> Job:
    job = cast(Job | None, await session.scalar(_owned_job_query(job_id, user)))
    if job is None:
        raise HTTPException(404, "This job could not be found.")
    if job.status not in {"failed", "retrying"}:
        raise HTTPException(409, "Only failed jobs can be retried.")
    retry_render = job.error_code == "render_error" and job.source_object_key and job.transcript
    job.retry_count += 1
    job.error_code = None
    job.error_message = None
    if retry_render:
        task_to_run = render_selected_clips
        job.progress = max(job.progress, 74)
        job.status = "rendering"
    elif job.source_object_key and job.transcript:
        task_to_run = analyze_video_job
        job.progress = 50
        job.status = "transcribed"
    else:
        task_to_run = process_video_job
        job.progress = 0
        job.status = "queued"
    session.add(
        JobEvent(
            id=str(uuid4()),
            job_id=job_id,
            step="retry",
            status="queued",
            progress=job.progress,
            message="The job has been queued for another attempt.",
            details={"retry_count": job.retry_count},
        )
    )
    await session.commit()
    try:
        task = await asyncio.to_thread(task_to_run.delay, job_id)
    except Exception as exc:
        job.status = "failed"
        job.error_code = "queue_unavailable"
        job.error_message = "The processing queue is unavailable. Start the worker services and retry this job."
        await session.commit()
        raise HTTPException(503, job.error_message) from exc
    job.task_id = task.id
    await session.commit()
    await session.refresh(job)
    return job


@router.post("/{job_id}/cancel", response_model=JobResponse)
async def cancel_job(job_id: str, user: CurrentUser, session: SessionDep) -> Job:
    job = cast(Job | None, await session.scalar(_owned_job_query(job_id, user)))
    if job is None:
        raise HTTPException(404, "This job could not be found.")
    if job.status in {"ready", "failed", "cancelled"}:
        raise HTTPException(409, "This job is already finished.")
    job.status = "cancelled"
    job.eta_seconds = None
    session.add(
        JobEvent(
            id=str(uuid4()),
            job_id=job_id,
            step="cancelled",
            status="cancelled",
            progress=job.progress,
            message="Processing was cancelled.",
            details={},
        )
    )
    await session.commit()
    if job.task_id:
        try:
            await asyncio.to_thread(celery.control.revoke, job.task_id, terminate=False)
        except Exception:
            logger.warning("could not revoke worker task for cancelled job %s", job_id)
    for prefix in (f"sources/{job_id}/", f"previews/{job_id}/"):
        try:
            await asyncio.to_thread(delete_prefix, prefix)
        except Exception:
            logger.warning("could not immediately clean storage for cancelled job %s", job_id)
    await session.refresh(job)
    return job


@router.post("/{job_id}/render", response_model=JobResponse, status_code=status.HTTP_202_ACCEPTED)
async def render_job(job_id: str, user: CurrentUser, session: SessionDep) -> Job:
    job = cast(Job | None, await session.scalar(_owned_job_query(job_id, user)))
    if job is None:
        raise HTTPException(404, "This job could not be found.")
    if job.status != "suggestions":
        raise HTTPException(409, "This job is not waiting for clip selection.")
    selected_count = await session.scalar(
        select(func.count()).select_from(Clip).where(Clip.job_id == job_id, Clip.selected.is_(True))
    )
    if not selected_count:
        raise HTTPException(422, "Select at least one clip before starting the render.")
    if not job.source_object_key:
        raise HTTPException(409, "The temporary source is no longer available. Retry source analysis.")
    job.status = "rendering"
    job.progress = 74
    session.add(
        JobEvent(
            id=str(uuid4()),
            job_id=job_id,
            step="render",
            status="queued",
            progress=74,
            message=f"Rendering {selected_count} selected clips.",
            details={"selected_count": int(selected_count)},
        )
    )
    await session.commit()
    try:
        task = await asyncio.to_thread(render_selected_clips.delay, job_id)
    except Exception as exc:
        job.status = "suggestions"
        job.error_code = "queue_unavailable"
        job.error_message = "The processing queue is unavailable. Start the worker services and try again."
        await session.commit()
        raise HTTPException(503, job.error_message) from exc
    job.task_id = task.id
    await session.commit()
    await session.refresh(job)
    return job


@router.delete("/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_job(job_id: str, user: CurrentUser, session: SessionDep) -> Response:
    job = await session.scalar(_owned_job_query(job_id, user))
    if job is None:
        raise HTTPException(404, "This job could not be found.")
    job.status = "cancelled"
    await session.commit()
    if job.task_id:
        try:
            await asyncio.to_thread(celery.control.revoke, job.task_id, terminate=False)
        except Exception:
            logger.warning("could not revoke worker task for deleted job %s", job_id)
    await asyncio.to_thread(delete_prefix, f"sources/{job_id}/")
    await asyncio.to_thread(delete_prefix, f"previews/{job_id}/")
    await asyncio.to_thread(delete_prefix, f"clips/{job_id}/")
    await session.delete(job)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
