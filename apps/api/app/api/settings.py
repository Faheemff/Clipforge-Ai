"""Owner-scoped provider credentials and creator defaults."""

from __future__ import annotations

import json
from uuid import uuid4

from fastapi import APIRouter
from sqlalchemy import select

from app.api.deps import CurrentUser, SessionDep
from app.core.config import get_settings
from app.core.vault import encrypt_secret
from app.db.models import ChannelProfile, Setting, User
from app.schemas.settings import SettingsResponse, SettingsUpdate

router = APIRouter(prefix="/settings", tags=["settings"])

_DEFAULTS: dict[str, object] = {
    "llm_provider": "none",
    "llm_model": "",
    "image_provider": "local",
    "tts_provider": "local",
    "default_quality": 1080,
    "retention_days": 7,
    "default_niche": "",
    "caption_style": "word_highlight",
    "caption_font": "DejaVu Sans",
    "caption_color": "#FFFFFF",
    "caption_position": "bottom",
}


async def _setting_values(session: SessionDep, owner_id: str) -> dict[str, str]:
    rows = await session.scalars(select(Setting).where(Setting.owner_id == owner_id))
    return {row.key: row.value for row in rows if not row.secret}


async def _response(session: SessionDep, user: User) -> SettingsResponse:
    values = await _setting_values(session, user.id)
    try:
        preferences = json.loads(values.get("preferences", "{}"))
    except json.JSONDecodeError:
        preferences = {}
    settings = get_settings()
    encrypted_keys = await session.scalars(
        select(Setting.key).where(Setting.owner_id == user.id, Setting.secret.is_(True))
    )
    stored = set(encrypted_keys)
    profile = await session.scalar(select(ChannelProfile).where(ChannelProfile.owner_id == user.id))
    brand_kit = profile.brand_kit if profile else {}
    provider_keys = {
        "openai": bool(settings.openai_api_key and settings.openai_api_key.get_secret_value())
        or "secret:openai_api_key" in stored,
        "anthropic": bool(settings.anthropic_api_key and settings.anthropic_api_key.get_secret_value())
        or "secret:anthropic_api_key" in stored,
        "gemini": bool(settings.gemini_api_key and settings.gemini_api_key.get_secret_value())
        or "secret:gemini_api_key" in stored,
        "image": bool(settings.image_api_key and settings.image_api_key.get_secret_value())
        or "secret:image_api_key" in stored,
        "tts": bool(settings.tts_api_key and settings.tts_api_key.get_secret_value()) or "secret:tts_api_key" in stored,
    }
    return SettingsResponse(
        **{key: preferences.get(key, value) for key, value in _DEFAULTS.items()},
        brand_kit=brand_kit,
        provider_keys=provider_keys,
    )


async def _store(session: SessionDep, user: User, key: str, value: str, *, secret: bool = False) -> None:
    row = await session.scalar(select(Setting).where(Setting.owner_id == user.id, Setting.key == key))
    if row is None:
        row = Setting(id=str(uuid4()), owner_id=user.id, key=key, value=value, secret=secret)
        session.add(row)
    else:
        row.value = value
        row.secret = secret


@router.get("", response_model=SettingsResponse)
async def get_user_settings(user: CurrentUser, session: SessionDep) -> SettingsResponse:
    """Return current preferences and key-presence flags, never secret values."""

    return await _response(session, user)


@router.put("", response_model=SettingsResponse)
async def update_user_settings(payload: SettingsUpdate, user: CurrentUser, session: SessionDep) -> SettingsResponse:
    """Store preferences and encrypt any updated provider credentials at rest."""

    preferences = payload.model_dump(exclude={"provider_keys", "brand_kit"})
    await _store(session, user, "preferences", json.dumps(preferences, ensure_ascii=False))
    await _store(session, user, "llm_provider", payload.llm_provider)
    await _store(session, user, "llm_model", payload.llm_model)
    await _store(session, user, "image_provider", payload.image_provider)
    await _store(session, user, "tts_provider", payload.tts_provider)
    profile = await session.scalar(select(ChannelProfile).where(ChannelProfile.owner_id == user.id))
    if profile is None:
        profile = ChannelProfile(
            id=str(uuid4()),
            owner_id=user.id,
            niche=payload.default_niche,
            goals={},
            stats={},
            brand_kit=payload.brand_kit,
        )
        session.add(profile)
    else:
        profile.niche = payload.default_niche
        profile.brand_kit = payload.brand_kit

    for provider, supplied in payload.provider_keys.items():
        key_name = {"image": "image_api_key", "tts": "tts_api_key"}.get(provider, f"{provider}_api_key")
        key = f"secret:{key_name}"
        existing = await session.scalar(select(Setting).where(Setting.owner_id == user.id, Setting.key == key))
        if supplied is None:
            if existing is not None:
                await session.delete(existing)
            continue
        secret = supplied.strip()
        if not secret:
            continue
        await _store(session, user, key, encrypt_secret(secret), secret=True)

    await session.commit()
    return await _response(session, user)
