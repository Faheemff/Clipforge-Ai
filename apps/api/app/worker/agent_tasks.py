"""Background tasks for generated story-video artifacts."""

from __future__ import annotations

import asyncio
import logging
import tempfile
from pathlib import Path
from uuid import uuid4

from app.core.config import get_settings
from app.db.models import AgentRun, AgentStep
from app.db.session import SessionFactory
from app.services.storage import upload_file
from app.services.story_video import render_story_video
from app.worker.celery_app import celery

logger = logging.getLogger("clipforge.worker.agents")


@celery.task(name="app.worker.agent_tasks.generate_video_agent", ignore_result=True)  # type: ignore[untyped-decorator]
def generate_video_agent(run_id: str) -> None:
    """Render a saved storyboard in the isolated video worker."""

    asyncio.run(_generate_video_agent(run_id))


async def _generate_video_agent(run_id: str) -> None:
    async with SessionFactory() as session:
        run = await session.get(AgentRun, run_id)
        if run is None or run.agent_type != "video":
            return
        if run.result_json.get("rendering_status") == "ready":
            return
        owner_id = run.owner_id
        result = dict(run.result_json)
        run.result_json = {**result, "rendering_status": "rendering"}
        await session.commit()

    root = Path(get_settings().temp_root)
    await asyncio.to_thread(root.mkdir, parents=True, exist_ok=True)
    try:
        with tempfile.TemporaryDirectory(prefix=f"clipforge-story-{run_id[:8]}-", dir=root) as folder:
            workspace = Path(folder)
            metadata = await render_story_video(owner_id, result, workspace)
            video_path = Path(str(metadata.pop("path")))
            object_key = f"agent-videos/{owner_id}/{run_id}.mp4"
            await asyncio.to_thread(upload_file, video_path, object_key)
        async with SessionFactory() as session:
            run = await session.get(AgentRun, run_id)
            if run is None:
                return
            run.result_json = {
                **result,
                **metadata,
                "video_object_key": object_key,
                "rendering_status": "ready",
            }
            session.add(
                AgentStep(
                    id=str(uuid4()),
                    run_id=run_id,
                    order_index=4,
                    tool_name="render_and_store_video",
                    input_json={"width": 1080, "height": 1920},
                    output_json={"status": "ready", "duration_seconds": metadata.get("duration_seconds")},
                )
            )
            await session.commit()
    except Exception as exc:
        logger.exception("story video rendering failed for agent run %s", run_id)
        async with SessionFactory() as session:
            run = await session.get(AgentRun, run_id)
            if run is not None:
                run.result_json = {**result, "rendering_status": "failed"}
                run.error_summary = "Video rendering failed. Review the worker logs and retry the run."
                session.add(
                    AgentStep(
                        id=str(uuid4()),
                        run_id=run_id,
                        order_index=4,
                        tool_name="render_video_error",
                        input_json={},
                        output_json={"error_type": type(exc).__name__},
                    )
                )
                await session.commit()
