"""Typed settings request and response contracts."""

from typing import Annotated, Literal

from pydantic import BaseModel, Field


class SettingsUpdate(BaseModel):
    llm_provider: Literal["none", "openai", "anthropic", "gemini", "ollama"] = "none"
    llm_model: Annotated[str, Field(max_length=160)] = ""
    image_provider: Literal["local", "openai"] = "local"
    tts_provider: Literal["local", "openai"] = "local"
    default_quality: Literal[720, 1080, 1440, 2160] = 1080
    retention_days: Annotated[int, Field(ge=1, le=365)] = 7
    default_niche: Annotated[str, Field(max_length=300)] = ""
    caption_style: Literal["word_highlight", "minimal", "karaoke"] = "word_highlight"
    caption_font: Annotated[str, Field(min_length=1, max_length=60)] = "DejaVu Sans"
    caption_color: Annotated[str, Field(pattern=r"^#[0-9A-Fa-f]{6}$")] = "#FFFFFF"
    caption_position: Literal["top", "center", "bottom"] = "bottom"
    brand_kit: dict[str, object] = Field(default_factory=dict)
    provider_keys: dict[Literal["openai", "anthropic", "gemini", "image", "tts"], str | None] = Field(
        default_factory=dict
    )


class SettingsResponse(BaseModel):
    llm_provider: str
    llm_model: str
    image_provider: str
    tts_provider: str
    default_quality: int
    retention_days: int
    default_niche: str
    caption_style: str
    caption_font: str
    caption_color: str
    caption_position: str
    brand_kit: dict[str, object]
    provider_keys: dict[str, bool]
