"""Authenticated channel-agent, planning, and analytics routes."""

from __future__ import annotations

import asyncio
import csv
import io
import shutil
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated
from uuid import uuid4
from zoneinfo import ZoneInfo

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import select
from starlette.background import BackgroundTask

from app.api.deps import CurrentUser, SessionDep
from app.core.config import get_settings
from app.db.models import AgentRun, AgentStep, AnalyticsImport, ChannelProfile, User
from app.schemas.agents import (
    AgentChatRequest,
    AgentInfo,
    AgentRunRequest,
    AgentRunResponse,
    AgentStepResponse,
    AgentType,
    AnalyticsImportResponse,
    ChannelProfileRequest,
    ChannelProfileResponse,
    TodayPlanResponse,
)
from app.services.agents import available_agents, generate_agent_output
from app.services.storage import download_file

router = APIRouter(tags=["agents"])
_ZONE = ZoneInfo("Asia/Karachi")
_MAX_CSV_BYTES = 5 * 1024 * 1024
_MAX_CSV_ROWS = 10_000


def _run_payload(run: AgentRun, steps: list[AgentStep] | None = None) -> AgentRunResponse:
    result = {key: value for key, value in run.result_json.items() if key != "video_object_key"}
    result["download_available"] = bool(run.result_json.get("video_object_key"))
    return AgentRunResponse(
        id=run.id,
        agent_type=run.agent_type,
        input_json=run.input_json,
        result_json=result,
        status=run.status,
        error_summary=run.error_summary,
        started_at=run.started_at,
        finished_at=run.finished_at,
        steps=[
            AgentStepResponse(
                id=step.id,
                order_index=step.order_index,
                tool_name=step.tool_name,
                input_json=step.input_json,
                output_json=step.output_json,
                created_at=step.created_at,
            )
            for step in (steps or [])
        ],
    )


async def _profile(session: SessionDep, user: User) -> ChannelProfile:
    profile = await session.scalar(select(ChannelProfile).where(ChannelProfile.owner_id == user.id))
    if profile is None:
        profile = ChannelProfile(id=str(uuid4()), owner_id=user.id, niche="", goals={}, stats={}, brand_kit={})
        session.add(profile)
        await session.commit()
        await session.refresh(profile)
    return profile


async def _run_agent(
    agent_type: AgentType,
    request_input: dict[str, object],
    user: User,
    session: SessionDep,
) -> AgentRunResponse:
    profile = await _profile(session, user)
    payload: dict[str, object] = {
        "niche": profile.niche,
        "goals": profile.goals,
        "stats": profile.stats,
        "brand_kit": profile.brand_kit,
        **request_input,
    }
    if agent_type == "analytics" and "rows" not in payload:
        imported = await session.scalar(
            select(AnalyticsImport)
            .where(AnalyticsImport.owner_id == user.id)
            .order_by(AnalyticsImport.imported_at.desc())
        )
        payload["rows"] = imported.rows_json if imported else []
    if agent_type == "planner":
        payload.setdefault("today", datetime.now(_ZONE).date().isoformat())

    previous = await session.scalars(
        select(AgentRun)
        .where(AgentRun.owner_id == user.id, AgentRun.status == "completed")
        .order_by(AgentRun.started_at.desc())
        .limit(5)
    )
    memory = [
        {"agent_type": run.agent_type, "summary": run.result_json.get("summary", "")}
        for run in reversed(list(previous))
    ]
    run = AgentRun(
        id=str(uuid4()),
        owner_id=user.id,
        agent_type=agent_type,
        input_json=payload,
        result_json={},
        status="running",
    )
    session.add(run)
    await session.commit()
    await session.refresh(run)

    analytics_rows = payload.get("rows")
    steps = [
        AgentStep(
            id=str(uuid4()),
            run_id=run.id,
            order_index=0,
            tool_name="load_channel_memory",
            input_json={"profile_id": profile.id},
            output_json={"niche_available": bool(profile.niche), "recent_run_count": len(memory)},
        ),
        AgentStep(
            id=str(uuid4()),
            run_id=run.id,
            order_index=1,
            tool_name="load_agent_context",
            input_json={"agent_type": agent_type},
            output_json={"analytics_rows": len(analytics_rows) if isinstance(analytics_rows, list) else None},
        ),
    ]
    try:
        result, provider_path = await generate_agent_output(agent_type, payload, owner_id=user.id, memory=memory)
        steps.extend(
            [
                AgentStep(
                    id=str(uuid4()),
                    run_id=run.id,
                    order_index=2,
                    tool_name="generate_structured_content",
                    input_json={"provider": provider_path, "agent_type": agent_type},
                    output_json={"status": "received"},
                ),
                AgentStep(
                    id=str(uuid4()),
                    run_id=run.id,
                    order_index=3,
                    tool_name="validate_output_schema",
                    input_json={"schema": agent_type},
                    output_json={"valid": True},
                ),
            ]
        )
        run.result_json = {
            **result,
            "provider_path": provider_path,
            **({"rendering_status": "queued"} if agent_type == "video" else {}),
        }
        run.status = "completed"
        run.finished_at = datetime.now(UTC)
        session.add_all(steps)
        await session.commit()
        if agent_type == "video":
            try:
                from app.worker.agent_tasks import generate_video_agent

                await asyncio.to_thread(generate_video_agent.delay, run.id)
            except Exception as exc:
                run.result_json = {**run.result_json, "rendering_status": "unavailable"}
                run.error_summary = "The video worker is unavailable. Start it and retry the storyboard."
                session.add(
                    AgentStep(
                        id=str(uuid4()),
                        run_id=run.id,
                        order_index=4,
                        tool_name="queue_video_render",
                        input_json={},
                        output_json={"error_type": type(exc).__name__},
                    )
                )
                await session.commit()
    except Exception as exc:
        run.status = "failed"
        run.error_summary = "The agent could not complete this request. Check provider settings and try again."
        run.finished_at = datetime.now(UTC)
        steps.append(
            AgentStep(
                id=str(uuid4()),
                run_id=run.id,
                order_index=2,
                tool_name="handle_agent_error",
                input_json={},
                output_json={"error_type": type(exc).__name__},
            )
        )
        session.add_all(steps)
        await session.commit()
        raise HTTPException(502, run.error_summary) from exc
    await session.refresh(run)
    return _run_payload(run, steps)


@router.get("/agents", response_model=list[AgentInfo])
async def list_agents(user: CurrentUser) -> list[AgentInfo]:
    return [AgentInfo(**agent) for agent in available_agents()]


@router.post("/agents/{agent_type}/run", response_model=AgentRunResponse)
async def run_agent(
    agent_type: AgentType,
    request: AgentRunRequest,
    user: CurrentUser,
    session: SessionDep,
) -> AgentRunResponse:
    return await _run_agent(agent_type, request.input, user, session)


@router.post("/agents/chat", response_model=AgentRunResponse)
async def agent_chat(
    request: AgentChatRequest,
    user: CurrentUser,
    session: SessionDep,
) -> AgentRunResponse:
    return await _run_agent(
        request.agent_type,
        {"brief": request.message, "topic": request.message},
        user,
        session,
    )


@router.get("/agents/runs", response_model=list[AgentRunResponse])
async def list_agent_runs(
    user: CurrentUser,
    session: SessionDep,
    limit: int = 30,
) -> list[AgentRunResponse]:
    runs = await session.scalars(
        select(AgentRun)
        .where(AgentRun.owner_id == user.id)
        .order_by(AgentRun.started_at.desc())
        .limit(max(1, min(limit, 100)))
    )
    return [_run_payload(run) for run in runs]


@router.get("/agents/runs/{run_id}", response_model=AgentRunResponse)
async def get_agent_run(run_id: str, user: CurrentUser, session: SessionDep) -> AgentRunResponse:
    run = await session.scalar(select(AgentRun).where(AgentRun.id == run_id, AgentRun.owner_id == user.id))
    if run is None:
        raise HTTPException(404, "This agent run could not be found.")
    steps = await session.scalars(select(AgentStep).where(AgentStep.run_id == run.id).order_by(AgentStep.order_index))
    return _run_payload(run, list(steps))


@router.post("/agents/runs/{run_id}/retry", response_model=AgentRunResponse)
async def retry_agent_run(run_id: str, user: CurrentUser, session: SessionDep) -> AgentRunResponse:
    run = await session.scalar(select(AgentRun).where(AgentRun.id == run_id, AgentRun.owner_id == user.id))
    if run is None:
        raise HTTPException(404, "This agent run could not be found.")
    if run.agent_type != "video":
        return await _run_agent(run.agent_type, run.input_json, user, session)  # type: ignore[arg-type]
    run.result_json = {**run.result_json, "rendering_status": "queued"}
    run.error_summary = None
    await session.commit()
    try:
        from app.worker.agent_tasks import generate_video_agent

        await asyncio.to_thread(generate_video_agent.delay, run.id)
    except Exception as exc:
        run.result_json = {**run.result_json, "rendering_status": "unavailable"}
        run.error_summary = "The video worker is unavailable. Start it and retry the storyboard."
        session.add(
            AgentStep(
                id=str(uuid4()),
                run_id=run.id,
                order_index=5,
                tool_name="queue_video_render",
                input_json={},
                output_json={"error_type": type(exc).__name__},
            )
        )
        await session.commit()
    await session.refresh(run)
    return _run_payload(run)


@router.get("/agents/runs/{run_id}/download")
async def download_agent_video(run_id: str, user: CurrentUser, session: SessionDep) -> FileResponse:
    run = await session.scalar(select(AgentRun).where(AgentRun.id == run_id, AgentRun.owner_id == user.id))
    if run is None:
        raise HTTPException(404, "This agent run could not be found.")
    object_key = run.result_json.get("video_object_key")
    if not isinstance(object_key, str):
        raise HTTPException(409, "This storyboard video is not ready to download yet.")
    root = Path(get_settings().temp_root)
    await asyncio.to_thread(root.mkdir, parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="clipforge-agent-download-", dir=root))
    output = folder / f"clipforge-story-{run.id[:8]}.mp4"
    try:
        await asyncio.to_thread(download_file, object_key, output)
    except Exception as exc:
        shutil.rmtree(folder, ignore_errors=True)
        raise HTTPException(503, "The generated video is temporarily unavailable.") from exc
    return FileResponse(
        output,
        media_type="video/mp4",
        filename=output.name,
        background=BackgroundTask(shutil.rmtree, folder, ignore_errors=True),
    )


@router.get("/agents/today", response_model=TodayPlanResponse)
async def today_plan(user: CurrentUser, session: SessionDep) -> TodayPlanResponse:
    today = datetime.now(_ZONE).date()
    runs = await session.scalars(
        select(AgentRun)
        .where(AgentRun.owner_id == user.id, AgentRun.agent_type == "planner", AgentRun.status == "completed")
        .order_by(AgentRun.started_at.desc())
        .limit(30)
    )
    for run in runs:
        suggestions = run.result_json.get("suggestions", [])
        if isinstance(suggestions, list) and any(
            isinstance(item, dict) and item.get("date") == today.isoformat() for item in suggestions
        ):
            return TodayPlanResponse(date=today, suggestions=suggestions, run_id=run.id)
    generated = await _run_agent("planner", {"today": today.isoformat()}, user, session)
    suggestions = generated.result_json.get("suggestions", [])
    return TodayPlanResponse(date=today, suggestions=suggestions, run_id=generated.id)


@router.get("/channel/profile", response_model=ChannelProfileResponse)
async def get_channel_profile(user: CurrentUser, session: SessionDep) -> ChannelProfileResponse:
    profile = await _profile(session, user)
    return ChannelProfileResponse(
        niche=profile.niche,
        goals=profile.goals,
        stats=profile.stats,
        brand_kit=profile.brand_kit,
        updated_at=profile.updated_at,
    )


@router.put("/channel/profile", response_model=ChannelProfileResponse)
async def update_channel_profile(
    request: ChannelProfileRequest,
    user: CurrentUser,
    session: SessionDep,
) -> ChannelProfileResponse:
    profile = await _profile(session, user)
    profile.niche = request.niche
    profile.goals = request.goals
    profile.stats = request.stats
    profile.brand_kit = request.brand_kit
    await session.commit()
    await session.refresh(profile)
    return ChannelProfileResponse(
        niche=profile.niche,
        goals=profile.goals,
        stats=profile.stats,
        brand_kit=profile.brand_kit,
        updated_at=profile.updated_at,
    )


@router.post("/analytics/import", response_model=AnalyticsImportResponse, status_code=201)
async def import_analytics_csv(
    user: CurrentUser,
    session: SessionDep,
    file: Annotated[UploadFile, File()],
) -> AnalyticsImportResponse:
    filename = (file.filename or "analytics.csv").replace("\\", "/").split("/")[-1]
    if not filename.lower().endswith(".csv"):
        raise HTTPException(415, "Upload a YouTube Studio CSV export.")
    content = await file.read(_MAX_CSV_BYTES + 1)
    if len(content) > _MAX_CSV_BYTES:
        raise HTTPException(413, "CSV files must be 5 MB or smaller.")
    try:
        reader = csv.DictReader(io.StringIO(content.decode("utf-8-sig")))
        if not reader.fieldnames:
            raise ValueError("missing column headers")
        original_headers = list(reader.fieldnames[:60])
        headers = [str(header or "").strip()[:120] for header in original_headers]
        rows: list[dict[str, object]] = []
        for row in reader:
            if len(rows) >= _MAX_CSV_ROWS:
                raise HTTPException(413, "CSV files may contain at most 10,000 data rows.")
            cleaned: dict[str, object] = {}
            for original, header in zip(original_headers, headers, strict=True):
                value = str(row.get(original, "") or "").strip()[:1000]
                if not value:
                    cleaned[header] = ""
                    continue
                try:
                    number = float(value.replace(",", ""))
                    cleaned[header] = int(number) if number.is_integer() else number
                except ValueError:
                    cleaned[header] = value
            if any(cleaned.values()):
                rows.append(cleaned)
    except (UnicodeDecodeError, csv.Error, ValueError) as exc:
        raise HTTPException(400, "The CSV could not be read. Export it from YouTube Studio and try again.") from exc

    imported = AnalyticsImport(id=str(uuid4()), owner_id=user.id, filename=filename, rows_json=rows)
    session.add(imported)
    await session.commit()
    await session.refresh(imported)
    return AnalyticsImportResponse(
        id=imported.id, filename=imported.filename, row_count=len(rows), imported_at=imported.imported_at
    )


@router.get("/analytics/imports", response_model=list[AnalyticsImportResponse])
async def list_analytics_imports(user: CurrentUser, session: SessionDep) -> list[AnalyticsImportResponse]:
    imports = await session.scalars(
        select(AnalyticsImport).where(AnalyticsImport.owner_id == user.id).order_by(AnalyticsImport.imported_at.desc())
    )
    return [
        AnalyticsImportResponse(
            id=item.id, filename=item.filename, row_count=len(item.rows_json), imported_at=item.imported_at
        )
        for item in imports
    ]
