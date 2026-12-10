"""Password hashing and short-lived signed session tokens."""

from datetime import UTC, datetime, timedelta

import jwt
from pwdlib import PasswordHash

from app.core.config import get_settings

password_hash = PasswordHash.recommended()


def hash_password(password: str) -> str:
    """Hash a plaintext password with the recommended Argon2 settings."""

    return password_hash.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    """Constant-time verification of a password against its hash."""

    return password_hash.verify(password, hashed)


def create_access_token(user_id: str) -> str:
    """Create a signed, expiring session token for the local user."""

    settings = get_settings()
    now = datetime.now(UTC)
    return jwt.encode(
        {"sub": user_id, "iat": now, "exp": now + timedelta(hours=settings.auth_token_hours)},
        settings.app_secret_key.get_secret_value(),
        algorithm="HS256",
    )


def decode_access_token(token: str) -> str | None:
    """Validate token signature and expiry, returning its subject if valid."""

    settings = get_settings()
    try:
        payload = jwt.decode(token, settings.app_secret_key.get_secret_value(), algorithms=["HS256"])
    except jwt.PyJWTError:
        return None
    subject = payload.get("sub")
    return subject if isinstance(subject, str) else None
