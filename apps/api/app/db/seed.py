"""Seed an existing local account with clearly labeled sample agent history."""

from __future__ import annotations

import argparse
import asyncio
from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import select

from app.db.models import AgentRun, AgentStep, ChannelProfile, User
from app.db.session import SessionFactory
from app.schemas.agents import AgentType
from app.services.agents import _fallback


async def seed_demo_data(username: str) -> int:
    """Add an example channel profile and two deterministic, reviewable agent runs."""

    async with SessionFactory() as session:
        user = await session.scalar(select(User).where(User.username == username, User.active.is_(True)))
        if user is None:
            raise ValueError(f"No active ClipForge account named {username!r} exists yet.")

        profile = await session.scalar(select(ChannelProfile).where(ChannelProfile.owner_id == user.id))
        if profile is None:
            profile = ChannelProfile(
                id=str(uuid4()),
                owner_id=user.id,
                niche="Practical creator education",
                goals={"weekly_uploads": 4, "horizon_months": 12},
                stats={"subscribers": 0, "note": "Replace these demo values with current channel data."},
                brand_kit={},
            )
            session.add(profile)

        seeded = 0
        examples: tuple[tuple[AgentType, dict[str, object]], ...] = (
            (
                "strategist",
                {"niche": "Practical creator education", "goal": "publish consistently and learn from retention"},
            ),
            (
                "planner",
                {"niche": "Practical creator education", "topic": "a repeatable short-form workflow"},
            ),
        )
        for agent_type, payload in examples:
            prior = await session.scalar(
                select(AgentRun).where(
                    AgentRun.owner_id == user.id,
                    AgentRun.agent_type == agent_type,
                    AgentRun.input_json["seed"].as_string() == "demo-v1",
                )
            )
            if prior is not None:
                continue
            result = _fallback(agent_type, payload)
            run_id = str(uuid4())
            session.add(
                AgentRun(
                    id=run_id,
                    owner_id=user.id,
                    agent_type=agent_type,
                    input_json={**payload, "seed": "demo-v1"},
                    result_json=result,
                    status="completed",
                    error_summary=None,
                    finished_at=datetime.now(UTC),
                )
            )
            session.add(
                AgentStep(
                    id=str(uuid4()),
                    run_id=run_id,
                    order_index=0,
                    tool_name="local_fallback",
                    input_json={"seed": "demo-v1"},
                    output_json={"summary": "Generated demo content locally; no external provider was called."},
                )
            )
            seeded += 1

        await session.commit()
        return seeded


def main() -> None:
    parser = argparse.ArgumentParser(description="Add sample agent history to an existing ClipForge account.")
    parser.add_argument("--username", required=True, help="Existing local ClipForge username")
    args = parser.parse_args()
    inserted = asyncio.run(seed_demo_data(args.username))
    print(f"Seeded {inserted} demo agent runs for {args.username}.")


if __name__ == "__main__":
    main()
