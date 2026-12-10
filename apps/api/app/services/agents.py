"""Tool-oriented channel agents with validated LLM and local fallback paths."""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from pydantic import BaseModel, Field, ValidationError

from app.schemas.agents import AgentType
from app.services.llm import LLMClient, LLMProviderError

_ZONE = ZoneInfo("Asia/Karachi")


class RoadmapMonth(BaseModel):
    month: int = Field(ge=1, le=12)
    focus: str = Field(min_length=4, max_length=180)
    weekly_themes: list[str] = Field(min_length=4, max_length=6)
    kpis: list[str] = Field(min_length=2, max_length=6)


class RoadmapOutput(BaseModel):
    summary: str
    months: list[RoadmapMonth] = Field(min_length=12, max_length=12)


class PostSuggestion(BaseModel):
    date: str
    format: str
    title: str
    hook: str
    outline: list[str] = Field(min_length=3, max_length=8)
    best_time: str


class PlannerOutput(BaseModel):
    summary: str
    suggestions: list[PostSuggestion] = Field(min_length=3, max_length=14)


class ScriptScene(BaseModel):
    scene: int = Field(ge=1)
    seconds: int = Field(ge=3, le=180)
    narration: str = Field(min_length=4, max_length=2400)
    visual_prompt: str = Field(min_length=4, max_length=1000)


class ScriptOutput(BaseModel):
    title: str
    format: str
    estimated_minutes: int = Field(ge=1, le=60)
    scenes: list[ScriptScene] = Field(min_length=3, max_length=30)


class VideoOutput(ScriptOutput):
    visual_style: str
    voiceover: str
    rendering_status: str = "storyboard_ready"


class SeoOutput(BaseModel):
    keyword_ideas: list[str] = Field(min_length=5, max_length=20)
    title_options: list[str] = Field(min_length=3, max_length=10)
    description: str = Field(min_length=20, max_length=5000)
    hashtags: list[str] = Field(min_length=10, max_length=30)
    thumbnail_concepts: list[str] = Field(min_length=3, max_length=8)
    ab_test_titles: list[str] = Field(min_length=2, max_length=4)


class AnalyticsOutput(BaseModel):
    summary: str
    patterns: list[str] = Field(min_length=1, max_length=12)
    recommendations: list[str] = Field(min_length=3, max_length=12)
    metrics: dict[str, float | int | str]


class RepurposeItem(BaseModel):
    day: int = Field(ge=1, le=7)
    format: str
    title: str
    hook: str
    outline: list[str] = Field(min_length=2, max_length=6)


class RepurposingOutput(BaseModel):
    summary: str
    week: list[RepurposeItem] = Field(min_length=7, max_length=7)


_OUTPUTS: dict[AgentType, type[BaseModel]] = {
    "strategist": RoadmapOutput,
    "planner": PlannerOutput,
    "script": ScriptOutput,
    "video": VideoOutput,
    "seo": SeoOutput,
    "analytics": AnalyticsOutput,
    "repurposing": RepurposingOutput,
}

_NAMES = {
    "strategist": "Channel strategist",
    "planner": "Daily content planner",
    "script": "Script and story writer",
    "video": "AI video producer",
    "seo": "YouTube SEO advisor",
    "analytics": "Channel analytics advisor",
    "repurposing": "Content repurposing planner",
}

_SYSTEMS: dict[AgentType, str] = {
    "strategist": (
        "Create a practical 12 month YouTube channel growth roadmap. Return JSON with summary "
        "and exactly 12 months; each month has month, focus, four weekly_themes, and measurable KPIs. "
        "Avoid guaranteeing growth."
    ),
    "planner": (
        "Create a useful 7 day YouTube content plan. Return JSON with summary and suggestions; each "
        "has date, format (Short, long video, or community), title, hook, 3-6 outline bullets, and "
        "best_time. Use Asia/Karachi dates and time labels."
    ),
    "script": (
        "Write a complete, speakable video script as 4-20 scenes. Return JSON with title, format, "
        "estimated_minutes and scenes; each scene has scene, seconds, narration, visual_prompt. "
        "Keep claims grounded in the supplied brief."
    ),
    "video": (
        "Create a production-ready short video script and storyboard. Return JSON with title, format, "
        "estimated_minutes, scenes, visual_style, voiceover and rendering_status. Each scene has "
        "scene, seconds, narration, visual_prompt. Use original generic visual prompts."
    ),
    "seo": (
        "Create YouTube SEO suggestions. Return JSON with 5-20 keyword_ideas, 3-10 title_options, "
        "a useful description, 10-30 hashtags, 3-8 thumbnail_concepts, and 2-4 ab_test_titles. "
        "Do not claim keyword search volume."
    ),
    "analytics": (
        "Analyze only the supplied channel analytics rows. Return JSON with summary, evidence-based "
        "patterns, 3-12 actionable recommendations, and numeric or string metrics. State when the "
        "dataset is too small."
    ),
    "repurposing": (
        "Turn the supplied long-form video brief into a 7 day plan. Return JSON with summary and "
        "exactly seven week items; each has day 1-7, format, title, hook, and 2-6 outline bullets. "
        "Include Shorts and community formats."
    ),
}


def _text(value: object, default: str = "") -> str:
    return value.strip() if isinstance(value, str) and value.strip() else default


def _fallback(agent_type: AgentType, payload: dict[str, object]) -> dict[str, Any]:
    niche = _text(payload.get("niche"), "your channel")
    goal = _text(payload.get("goal"), "build a consistent, returning audience")
    topic = _text(payload.get("topic"), niche)
    brief = _text(payload.get("brief"), topic)
    now = datetime.now(_ZONE).date()

    if agent_type == "strategist":
        months = []
        for month in range(1, 13):
            phase = (
                "Learn what resonates"
                if month <= 3
                else "Repeat proven formats"
                if month <= 6
                else "Build recognizable series"
                if month <= 9
                else "Review and scale winners"
            )
            months.append(
                {
                    "month": month,
                    "focus": f"{phase} around {niche}",
                    "weekly_themes": [
                        f"{niche}: practical lesson",
                        "A viewer question",
                        "Behind the process",
                        "A story with a clear takeaway",
                    ],
                    "kpis": ["Publish on the planned cadence", "Compare retention and returning viewers"],
                }
            )
        data: dict[str, Any] = {"summary": f"A measured 12 month plan focused on {goal}.", "months": months}
    elif agent_type == "planner":
        suggestions = []
        formats = ["Short", "Community", "Short", "Long video", "Short", "Community", "Short"]
        themes = [
            "one useful lesson",
            "ask viewers what they struggle with",
            "a common mistake",
            "a complete beginner guide",
            "a small win",
            "a quick poll",
            "a story and its lesson",
        ]
        for index, (fmt, theme) in enumerate(zip(formats, themes, strict=True)):
            plan_date = now.fromordinal(now.toordinal() + index)
            title = f"{theme.title()} in {niche}"
            suggestions.append(
                {
                    "date": plan_date.isoformat(),
                    "format": fmt,
                    "title": title,
                    "hook": f"Here is one {niche} idea you can use today.",
                    "outline": [
                        "Start with the viewer problem",
                        f"Explain {theme}",
                        "Show one example",
                        "End with a clear next step",
                    ],
                    "best_time": "18:00 Asia/Karachi (test against your audience data)",
                }
            )
        data = {
            "summary": f"A 7 day starter plan for {niche}; tune timing with your own audience analytics.",
            "suggestions": suggestions,
        }
    elif agent_type in ("script", "video"):
        scenes = [
            {
                "scene": 1,
                "seconds": 8,
                "narration": f"Most people approach {topic} the hard way. Here is a simpler place to start.",
                "visual_prompt": f"Clean opening title card about {topic}; bold readable title, calm modern colors.",
            },
            {
                "scene": 2,
                "seconds": 18,
                "narration": (
                    "First, identify the one result you want. Then remove the extra steps "
                    "that do not help you reach it."
                ),
                "visual_prompt": (
                    f"A simple three step diagram illustrating {topic}, with one highlighted first action."
                ),
            },
            {
                "scene": 3,
                "seconds": 20,
                "narration": (
                    "Try one small version today, notice what changes, and build on what works. "
                    "Consistency matters more than a perfect first attempt."
                ),
                "visual_prompt": (
                    f"A creator testing a small practical idea related to {topic}; encouraging, original illustration."
                ),
            },
            {
                "scene": 4,
                "seconds": 8,
                "narration": "Save this idea and tell me what you would like to see next.",
                "visual_prompt": "A friendly end card with a simple comment prompt and space for channel branding.",
            },
        ]
        common = {
            "title": f"A simpler way to approach {topic}",
            "format": "Educational video",
            "estimated_minutes": 2,
            "scenes": scenes,
        }
        data = (
            {
                **common,
                "visual_style": "Clean editorial motion cards with a consistent accent color",
                "voiceover": " ".join(str(scene["narration"]) for scene in scenes),
                "rendering_status": "storyboard_ready",
            }
            if agent_type == "video"
            else common
        )
    elif agent_type == "seo":
        data = {
            "keyword_ideas": [
                f"{topic} for beginners",
                f"how to improve {topic}",
                f"{topic} tips",
                f"{topic} mistakes",
                f"{topic} guide",
            ],
            "title_options": [
                f"A simpler way to approach {topic}",
                f"The {topic} mistake beginners can avoid",
                f"Start improving {topic} with this one step",
            ],
            "description": (
                f"A practical video about {topic}. Try the steps, share what worked for you, "
                f"and subscribe for more {niche} ideas.\n\n"
                "Keywords are suggestions only; compare them with YouTube Studio data."
            ),
            "hashtags": [
                "#youtube",
                "#shorts",
                "#creator",
                "#learn",
                "#tips",
                "#howto",
                "#video",
                "#content",
                "#community",
                "#growth",
            ],
            "thumbnail_concepts": [
                f"One clear visual about {topic}",
                "Before and after with a short label",
                "Creator pointing to the key step",
            ],
            "ab_test_titles": [f"A simpler way to approach {topic}", f"Try this {topic} tip today"],
        }
    elif agent_type == "analytics":
        rows = payload.get("rows", [])
        row_count = len(rows) if isinstance(rows, list) else 0
        data = {
            "summary": (
                f"Reviewed {row_count} imported analytics rows. Treat patterns as directional "
                "until you have enough comparable videos."
            ),
            "patterns": [
                "Compare retention by format and topic",
                "Look for repeatable winners across multiple uploads",
            ],
            "recommendations": [
                "Group videos by format before comparing views",
                "Review the first 30 seconds of your strongest retention videos",
                "Test one change per upload and log the result",
            ],
            "metrics": {"rows_reviewed": row_count},
        }
    else:
        week = []
        formats = ["Short", "Community", "Short", "Short", "Long video", "Community", "Short"]
        for day_number, fmt in enumerate(formats, 1):
            week.append(
                {
                    "day": day_number,
                    "format": fmt,
                    "title": f"{topic}: idea {day_number}",
                    "hook": f"A fresh angle on {topic}.",
                    "outline": [brief[:160], "Add one concrete example", "Invite a viewer response"],
                }
            )
        data = {"summary": f"A 7 day repurposing plan from the brief: {brief[:220]}", "week": week}

    output_model = _OUTPUTS[agent_type]
    return output_model.model_validate(data).model_dump(mode="json")


async def generate_agent_output(
    agent_type: AgentType,
    payload: dict[str, object],
    *,
    owner_id: str,
    memory: list[dict[str, object]],
) -> tuple[dict[str, Any], str]:
    """Generate one validated agent result and identify the execution path."""

    fallback = _fallback(agent_type, payload)
    client = LLMClient(owner_id=owner_id)
    if not await client.is_configured():
        return fallback, "local_fallback"

    prompt = json.dumps(
        {"channel_profile_and_request": payload, "recent_memory": memory[-5:]},
        ensure_ascii=False,
        default=str,
    )
    for _attempt in range(2):
        try:
            response = await client.complete(_SYSTEMS[agent_type], prompt, temperature=0.35)
            cleaned = response.strip()
            if cleaned.startswith("```"):
                cleaned = cleaned.split("\n", 1)[-1].rsplit("```", 1)[0].strip()
            start, end = cleaned.find("{"), cleaned.rfind("}")
            if start < 0 or end < start:
                raise ValueError("The agent did not return a JSON object.")
            result = _OUTPUTS[agent_type].model_validate_json(cleaned[start : end + 1])
            return result.model_dump(mode="json"), "configured_provider"
        except (LLMProviderError, ValidationError, ValueError, json.JSONDecodeError):
            continue
    return fallback, "local_fallback"


def available_agents() -> list[dict[str, str]]:
    """Describe supported agents for the UI."""

    descriptions = {
        "strategist": "Build a 12 month roadmap with monthly themes and measurable KPIs.",
        "planner": "Create daily and seven day post suggestions with hooks and outlines.",
        "script": "Write a full narration script with scene-by-scene visual prompts.",
        "video": "Produce a video-ready storyboard and voiceover package.",
        "seo": "Generate title tests, descriptions, keyword ideas, hashtags, and thumbnail concepts.",
        "analytics": "Review imported YouTube Studio CSV metrics and suggest experiments.",
        "repurposing": "Turn one source brief into a seven day multi-format content plan.",
    }
    return [{"id": key, "name": _NAMES[key], "description": descriptions[key]} for key in _NAMES]
