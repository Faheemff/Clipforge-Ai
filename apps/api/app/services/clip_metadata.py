"""LLM-assisted copy-ready titles, descriptions, hashtags, and pinned comments."""

from __future__ import annotations

import json
import re
from typing import Any

from pydantic import ValidationError

from app.schemas.metadata import ClipMetadata
from app.services.llm import LLMClient, LLMProviderError

_BASE_HASHTAGS = [
    "#shorts",
    "#youtube",
    "#creator",
    "#storytelling",
    "#learn",
    "#inspiration",
    "#contentcreator",
    "#motivation",
    "#community",
    "#video",
    "#ideas",
    "#growth",
    "#mindset",
    "#tips",
    "#shortformvideo",
]


def _hashtags(text: str, topic: str) -> list[str]:
    tags = list(_BASE_HASHTAGS)
    for token in re.findall(r"[A-Za-z][A-Za-z0-9]{2,}", f"{topic} {text}"):
        tag = "#" + token.lower()
        if tag not in tags:
            tags.append(tag)
        if len(tags) == 18:
            break
    return tags[:18]


def _local_metadata(topic: str, hook: str, transcript: str, niche_hint: str = "") -> ClipMetadata:
    clean_hook = re.sub(r"\s+", " ", hook).strip(" \t\r\n.!?\"'")
    clean_topic = re.sub(r"\s+", " ", topic).strip() or "The key moment"
    title_a = clean_hook[:96] or f"A moment about {clean_topic}"
    title_b = f"What most people miss about {clean_topic}"[:100]
    title_c = f"The {clean_topic} idea that changed everything"[:100]
    excerpt = re.sub(r"\s+", " ", transcript).strip()
    description = (
        (excerpt[:1200] + ("…" if len(excerpt) > 1200 else ""))
        + f"\n\nA short moment about {clean_topic}."
        + (f"\n\nMore on {niche_hint.strip()}." if niche_hint.strip() else "")
        + "\n\nSubscribe for more thoughtful videos."
    )
    return ClipMetadata(
        title_options=[title_a, title_b, title_c],
        description=description,
        hashtags=_hashtags(excerpt, clean_topic),
        pinned_comment="What part of this moment stayed with you? Share your take below.",
        thumbnail_text=clean_topic[:32].upper(),
    )


async def generate_clip_metadata(
    *,
    topic: str,
    hook: str,
    transcript: str,
    niche_hint: str = "",
    owner_id: str | None = None,
) -> dict[str, Any]:
    """Generate structured copy with local fallback and strict schema validation."""

    fallback = _local_metadata(topic, hook, transcript, niche_hint)
    client = LLMClient(owner_id=owner_id)
    if not await client.is_configured():
        return fallback.model_dump(mode="json")
    prompt = json.dumps(
        {"topic": topic, "hook": hook, "transcript": transcript[:5000], "niche_hint": niche_hint},
        ensure_ascii=False,
    )
    system = (
        "Write concise, accurate YouTube Shorts metadata. Return one JSON object with exactly: "
        "title_options (3 strings), description (string), hashtags (15 to 20 strings each beginning with #), "
        "pinned_comment (string), and thumbnail_text (string). Do not invent details that are not in the transcript."
    )
    for _attempt in range(2):
        try:
            response = (await client.complete(system, prompt, temperature=0.4)).strip()
            if response.startswith("```"):
                response = response.split("\n", 1)[-1].rsplit("```", 1)[0].strip()
            start, end = response.find("{"), response.rfind("}")
            if start < 0 or end < start:
                raise ValueError("The provider did not return a JSON object.")
            generated = ClipMetadata.model_validate_json(response[start : end + 1])
            generated.hashtags = list(
                dict.fromkeys(tag if tag.startswith("#") else f"#{tag}" for tag in generated.hashtags)
            )
            if not 15 <= len(generated.hashtags) <= 20:
                raise ValueError("The provider returned too few unique hashtags.")
            return generated.model_dump(mode="json")
        except (LLMProviderError, ValidationError, ValueError, json.JSONDecodeError):
            break
    return fallback.model_dump(mode="json")
