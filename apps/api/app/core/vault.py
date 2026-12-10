"""Small authenticated encryption helper for user-supplied provider keys."""

from __future__ import annotations

import base64
import hashlib

from cryptography.fernet import Fernet

from app.core.config import get_settings


def _fernet() -> Fernet:
    secret = get_settings().app_secret_key.get_secret_value().encode("utf-8")
    key = base64.urlsafe_b64encode(hashlib.sha256(secret).digest())
    return Fernet(key)


def encrypt_secret(value: str) -> str:
    """Encrypt a provider credential at rest using the configured app secret."""

    return _fernet().encrypt(value.encode("utf-8")).decode("ascii")


def decrypt_secret(value: str) -> str:
    """Decrypt an application-owned provider credential."""

    return _fernet().decrypt(value.encode("ascii")).decode("utf-8")
