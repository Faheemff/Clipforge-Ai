"""Provider-neutral text generation for structured analysis and channel agents."""

from __future__ import annotations

import json
from typing import Any, TypeGuard

import httpx
from pydantic import SecretStr

from app.core.config import get_settings


class LLMProviderError(RuntimeError):
    """Provider was unavailable or returned no usable text."""


class LLMClient:
    """Thin HTTP adapters for OpenAI, Anthropic, Gemini, and Ollama."""

    def __init__(self, owner_id: str | None = None) -> None:
        self.settings = get_settings()
        self.owner_id = owner_id
        self.provider = self.settings.llm_provider.lower()
        self.model = self.settings.llm_model
        self._keys: dict[str, SecretStr | None] = {}
        self._loaded = False

    async def is_configured(self) -> bool:
        await self._load_owner_preferences()
        if self.provider == "ollama":
            return True
        if self.provider in {"openai", "anthropic", "gemini"}:
            return _secret_is_set(await self._api_key(f"{self.provider}_api_key"))
        return False

    async def _load_owner_preferences(self) -> None:
        if self._loaded or self.owner_id is None:
            return
        from sqlalchemy import select

        from app.db.models import Setting
        from app.db.session import SessionFactory

        keys = {"llm_provider", "llm_model"}
        async with SessionFactory() as session:
            rows = await session.scalars(
                select(Setting).where(Setting.owner_id == self.owner_id, Setting.key.in_(keys))
            )
            preferences = {row.key: row.value for row in rows}
        self.provider = preferences.get("llm_provider", self.provider).lower()
        self.model = preferences.get("llm_model", self.model)
        self._loaded = True

    async def _api_key(self, key_name: str) -> SecretStr | None:
        if key_name in self._keys:
            return self._keys[key_name]
        configured = getattr(self.settings, key_name, None)
        if _secret_is_set(configured):
            self._keys[key_name] = configured
            return configured
        if self.owner_id is None:
            self._keys[key_name] = None
            return None

        from sqlalchemy import select

        from app.core.vault import decrypt_secret
        from app.db.models import Setting
        from app.db.session import SessionFactory

        async with SessionFactory() as session:
            row = await session.scalar(
                select(Setting).where(
                    Setting.owner_id == self.owner_id,
                    Setting.key == f"secret:{key_name}",
                )
            )
        secret = SecretStr(decrypt_secret(row.value)) if row is not None and row.value else None
        self._keys[key_name] = secret
        return secret

    async def complete(self, system: str, prompt: str, *, temperature: float = 0.2) -> str:
        """Generate text with the configured provider, keeping credentials out of logs."""

        await self._load_owner_preferences()
        provider = self.provider
        model = self.model
        timeout = httpx.Timeout(90.0, connect=10.0)
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                if provider == "openai":
                    key = await self._api_key("openai_api_key")
                    if not _secret_is_set(key):
                        raise LLMProviderError("An OpenAI API key is not configured.")
                    response = await client.post(
                        f"{self.settings.openai_base_url.rstrip('/')}/chat/completions",
                        headers={"Authorization": f"Bearer {key.get_secret_value()}"},
                        json={
                            "model": model or "gpt-4o-mini",
                            "temperature": temperature,
                            "response_format": {"type": "json_object"},
                            "messages": [
                                {"role": "system", "content": system},
                                {"role": "user", "content": prompt},
                            ],
                        },
                    )
                    data = _json_response(response)
                    return str(data["choices"][0]["message"]["content"])
                if provider == "anthropic":
                    key = await self._api_key("anthropic_api_key")
                    if not _secret_is_set(key):
                        raise LLMProviderError("An Anthropic API key is not configured.")
                    response = await client.post(
                        "https://api.anthropic.com/v1/messages",
                        headers={
                            "x-api-key": key.get_secret_value(),
                            "anthropic-version": "2023-06-01",
                            "content-type": "application/json",
                        },
                        json={
                            "model": model or "claude-3-5-haiku-latest",
                            "max_tokens": 4096,
                            "system": system,
                            "messages": [{"role": "user", "content": prompt}],
                            "temperature": temperature,
                        },
                    )
                    data = _json_response(response)
                    return "".join(str(part.get("text", "")) for part in data.get("content", []))
                if provider == "gemini":
                    key = await self._api_key("gemini_api_key")
                    if not _secret_is_set(key):
                        raise LLMProviderError("A Gemini API key is not configured.")
                    endpoint = (
                        "https://generativelanguage.googleapis.com/v1beta/models/"
                        f"{model or 'gemini-2.5-flash'}:generateContent"
                    )
                    response = await client.post(
                        endpoint,
                        params={"key": key.get_secret_value()},
                        json={
                            "systemInstruction": {"parts": [{"text": system}]},
                            "contents": [{"parts": [{"text": prompt}]}],
                            "generationConfig": {
                                "temperature": temperature,
                                "responseMimeType": "application/json",
                            },
                        },
                    )
                    data = _json_response(response)
                    return str(data["candidates"][0]["content"]["parts"][0]["text"])
                if provider == "ollama":
                    response = await client.post(
                        f"{self.settings.ollama_base_url.rstrip('/')}/api/chat",
                        json={
                            "model": model or "qwen2.5:7b",
                            "stream": False,
                            "format": "json",
                            "options": {"temperature": temperature},
                            "messages": [
                                {"role": "system", "content": system},
                                {"role": "user", "content": prompt},
                            ],
                        },
                    )
                    data = _json_response(response)
                    return str(data["message"]["content"])
        except LLMProviderError:
            raise
        except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError) as exc:
            raise LLMProviderError(
                f"The {provider or 'configured'} provider did not return a usable response."
            ) from exc
        raise LLMProviderError("Choose a configured LLM provider or use the local analysis fallback.")


def _json_response(response: httpx.Response) -> dict[str, Any]:
    if response.is_error:
        raise LLMProviderError(f"The LLM provider returned HTTP {response.status_code}.")
    data = response.json()
    if not isinstance(data, dict):
        raise LLMProviderError("The LLM provider returned an unexpected response format.")
    return data


def extract_json_array(text: str) -> str:
    """Extract an array from a JSON-only response, allowing a fenced wrapper."""

    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.split("\n", 1)[-1].rsplit("```", 1)[0].strip()
    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError:
        start, end = cleaned.find("["), cleaned.rfind("]")
        if start < 0 or end < start:
            raise
        cleaned = cleaned[start : end + 1]
        data = json.loads(cleaned)
    if isinstance(data, dict) and isinstance(data.get("candidates"), list):
        data = data["candidates"]
    if not isinstance(data, list):
        raise ValueError("The response must contain a JSON candidate array.")
    return json.dumps(data)


def _secret_is_set(value: SecretStr | None) -> TypeGuard[SecretStr]:
    return value is not None and bool(value.get_secret_value().strip())
