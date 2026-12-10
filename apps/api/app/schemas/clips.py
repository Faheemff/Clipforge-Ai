"""Clip suggestion and selection contracts."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ClipCandidate(BaseModel):
    start: Annotated[float, Field(ge=0)]
    end: Annotated[float, Field(gt=0)]
    virality_score: Annotated[int, Field(ge=0, le=100)]
    reason: Annotated[str, Field(min_length=8, max_length=800)]
    hook_line: Annotated[str, Field(min_length=1, max_length=300)]
    topic: Annotated[str, Field(min_length=1, max_length=300)]

    @model_validator(mode="after")
    def validate_interval(self) -> "ClipCandidate":
        if self.end <= self.start:
            raise ValueError("Clip end must be after clip start.")
        return self


class ClipResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    rank: int
    start_seconds: float
    end_seconds: float
    source_start_seconds: float
    source_end_seconds: float
    score: int
    reason: str
    hook_line: str
    topic: str
    selected: bool
    preview_url: str | None = None
    rendered_url: str | None = None
    metadata_json: dict[str, object]


class ClipEdit(BaseModel):
    id: str
    start_seconds: Annotated[float, Field(ge=0)]
    end_seconds: Annotated[float, Field(gt=0)]
    selected: bool

    @model_validator(mode="after")
    def validate_interval(self) -> "ClipEdit":
        if self.end_seconds <= self.start_seconds:
            raise ValueError("Clip end must be after clip start.")
        if self.end_seconds - self.start_seconds < 5:
            raise ValueError("Clips must be at least 5 seconds long.")
        if self.end_seconds - self.start_seconds > 180:
            raise ValueError("Clips cannot exceed 180 seconds.")
        return self


class ClipEditRequest(BaseModel):
    clips: Annotated[list[ClipEdit], Field(max_length=20)]
