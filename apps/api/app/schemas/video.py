"""Validated media and job request/response schemas."""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool, field_validator

from app.services.youtube import canonical_youtube_url


class VideoMetadataRequest(BaseModel):
    url: Annotated[str, Field(min_length=10, max_length=2048)]

    @field_validator("url")
    @classmethod
    def validate_url(cls, value: str) -> str:
        return canonical_youtube_url(value)


class FormatInfo(BaseModel):
    format_id: str
    height: int
    width: int | None
    extension: str
    fps: float | None
    dynamic_range: str
    hdr: bool
    has_audio: bool


class VideoMetadataResponse(BaseModel):
    url: str
    video_id: str
    title: str
    channel: str
    duration_seconds: float
    thumbnail_url: str | None
    formats: list[FormatInfo]
    available_heights: list[int]
    max_height: int | None
    hdr_available: bool


AspectRatio = Literal["9:16", "1:1", "4:5", "16:9"]
CaptionStyle = Literal["word_highlight", "minimal", "karaoke"]
CaptionPosition = Literal["top", "center", "bottom"]
Quality = Literal[720, 1080, 1440, 2160]


class JobOptions(BaseModel):
    clip_length_seconds: Annotated[int, Field(ge=5, le=180)] = 30
    quality: Quality = 1080
    hdr: bool = False
    aspect_ratio: AspectRatio = "9:16"
    captions: bool = True
    caption_style: CaptionStyle = "word_highlight"
    caption_font: Annotated[str, Field(min_length=1, max_length=60)] = "DejaVu Sans"
    caption_color: Annotated[str, Field(pattern=r"^#[0-9A-Fa-f]{6}$")] = "#FFFFFF"
    caption_position: CaptionPosition = "bottom"
    language_override: Annotated[str | None, Field(max_length=20)] = None
    auto_reframe: bool = True
    background_blur: bool = False
    max_clips: Annotated[int, Field(ge=1, le=20)] = 8
    niche_hint: Annotated[str, Field(max_length=500)] = ""


class JobCreate(BaseModel):
    source_url: Annotated[str, Field(min_length=10, max_length=2048)]
    consent: StrictBool
    options: JobOptions = Field(default_factory=JobOptions)

    @field_validator("source_url")
    @classmethod
    def validate_source_url(cls, value: str) -> str:
        return canonical_youtube_url(value)


class JobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    source_url: str
    title: str | None
    channel: str | None
    duration_seconds: float | None
    thumbnail_url: str | None
    options: dict[str, object]
    consent: bool
    consented_at: datetime
    status: str
    progress: int
    eta_seconds: int | None
    error_code: str | None
    error_message: str | None
    created_at: datetime


class JobEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    step: str
    status: str
    progress: int
    message: str
    details: dict[str, object]
    created_at: datetime
