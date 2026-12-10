"""Agent schema, fallback, and key-vault unit tests."""

from typing import cast

import pytest

from app.core.vault import decrypt_secret, encrypt_secret
from app.schemas.agents import AgentType
from app.services.agents import _fallback, available_agents


@pytest.mark.parametrize(
    "agent_type",
    cast(
        list[AgentType],
        ["strategist", "planner", "script", "video", "seo", "analytics", "repurposing"],
    ),
)
def test_local_agent_fallbacks_return_structured_results(agent_type: str) -> None:
    result = _fallback(
        agent_type,
        {
            "niche": "home cooking",
            "goal": "publish consistently",
            "topic": "quick lunches",
            "brief": "A simple lunch plan for a busy week",
            "rows": [{"Views": 1200, "Average view duration": 48}],
        },
    )

    assert result
    required = {
        "strategist": {"summary", "months"},
        "planner": {"summary", "suggestions"},
        "script": {"title", "scenes"},
        "video": {"title", "scenes", "voiceover"},
        "seo": {"keyword_ideas", "title_options", "hashtags"},
        "analytics": {"summary", "patterns", "recommendations", "metrics"},
        "repurposing": {"summary", "week"},
    }
    assert required[agent_type] <= result.keys()


def test_agent_catalog_contains_all_seven_tools() -> None:
    assert {agent["id"] for agent in available_agents()} == {
        "strategist",
        "planner",
        "script",
        "video",
        "seo",
        "analytics",
        "repurposing",
    }


def test_provider_keys_are_encrypted_and_round_trip() -> None:
    key = "provider-secret-for-test-only"
    encrypted = encrypt_secret(key)

    assert encrypted != key
    assert decrypt_secret(encrypted) == key
