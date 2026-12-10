"""Structured optional LLM scoring with validated local fallback."""

from __future__ import annotations

import json
from typing import Any

from pydantic import BaseModel, Field, TypeAdapter, ValidationError

from app.services.llm import LLMClient, LLMProviderError, extract_json_array


class ScoredCandidate(BaseModel):
    candidate_id: str
    start: float = Field(ge=0)
    end: float = Field(gt=0)
    virality_score: int = Field(ge=0, le=100)
    reason: str = Field(min_length=8, max_length=800)
    hook_line: str = Field(min_length=1, max_length=300)
    topic: str = Field(min_length=1, max_length=300)


_CANDIDATE_LIST = TypeAdapter(list[ScoredCandidate])


async def score_candidates(candidates: list[dict[str, Any]], *, owner_id: str | None = None) -> list[dict[str, Any]]:
    """Use the configured LLM to score local candidates, falling back safely."""

    client = LLMClient(owner_id=owner_id)
    if not await client.is_configured() or not candidates:
        return candidates
    supplied = candidates[:30]
    by_id = {f"candidate_{index}": item for index, item in enumerate(supplied)}
    payload = [
        {
            "candidate_id": identifier,
            "start": item["start"],
            "end": item["end"],
            "transcript": item["transcript"][:2500],
        }
        for identifier, item in by_id.items()
    ]
    system = (
        "You score candidate short video moments. Return one JSON object with a `candidates` array. "
        "For every item return candidate_id, start, end, virality_score (0-100), reason, hook_line, and topic. "
        "Use only supplied candidate IDs and keep each start and end exactly as supplied. Score coherence, "
        "a clear opening, a self-contained payoff, and a strong ending. Do not promise virality."
    )
    prompt = "Score these transcript moments. Return JSON only:\n" + json.dumps(payload, ensure_ascii=False)
    validation_note = ""
    for _attempt in range(3):
        try:
            response = await client.complete(system, prompt + validation_note, temperature=0.1)
            parsed = _CANDIDATE_LIST.validate_json(extract_json_array(response))
            if len(parsed) > len(by_id):
                raise ValueError("The response contains too many candidates.")
            output: list[dict[str, Any]] = []
            seen: set[str] = set()
            for item in parsed:
                source = by_id.get(item.candidate_id)
                if source is None or item.candidate_id in seen:
                    raise ValueError("The response contains an unknown or repeated candidate ID.")
                if abs(item.start - float(source["start"])) > 0.02 or abs(item.end - float(source["end"])) > 0.02:
                    raise ValueError("Candidate timestamps must match the provided sentence boundaries.")
                seen.add(item.candidate_id)
                output.append(
                    {
                        **source,
                        "virality_score": item.virality_score,
                        "reason": item.reason,
                        "hook_line": item.hook_line,
                        "topic": item.topic,
                    }
                )
            if not output:
                raise ValueError("The response contains no candidate scores.")
            for identifier, source in by_id.items():
                if identifier not in seen:
                    output.append(source)
            return sorted(output, key=lambda item: item["virality_score"], reverse=True)
        except (ValidationError, ValueError) as exc:
            validation_note = f"\nYour previous output was invalid ({str(exc)[:300]}). Return a corrected JSON object."
        except LLMProviderError:
            break
    return candidates
