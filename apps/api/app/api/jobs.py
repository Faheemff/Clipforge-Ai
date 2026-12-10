"""Consent-gated clip job lifecycle endpoints."""

import asyncio
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import select

from app.api.deps import CurrentUser, SessionDep
from app.db.models import Job, JobEvent, User
from app.schemas.video import JobCreate, JobEventResponse, JobResponse
from app.worker.tasks import process_video_job

router = APIRouter(prefix="/jobs", tags=["jobs"])


def _owned_job_query(job_id: str, user: User):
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
    job = await session.scalar(_owned_job_query(job_id, user))
    if job is None:
        raise HTTPException(404, "This job could not be found.")
    return job


@router.get("/{job_id}/events", response_model=list[JobEventResponse])
async def get_job_events(job_id: str, user: CurrentUser, session: SessionDep) -> list[JobEvent]:
    job = await session.scalar(_owned_job_query(job_id, user))
    if job is None:
        raise HTTPException(404, "This job could not be found.")
    events = await session.scalars(select(JobEvent).where(JobEvent.job_id == job_id).order_by(JobEvent.created_at))
    return list(events)
