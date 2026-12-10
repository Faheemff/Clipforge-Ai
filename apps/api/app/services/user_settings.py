"""Read owner-scoped settings and decrypt provider credentials on demand."""

from sqlalchemy import select

from app.core.vault import decrypt_secret
from app.db.models import Setting
from app.db.session import SessionFactory


async def get_user_value(owner_id: str, key: str, default: str = "") -> str:
    """Read a plain-text user setting without returning another owner's value."""

    async with SessionFactory() as session:
        row = await session.scalar(
            select(Setting).where(Setting.owner_id == owner_id, Setting.key == key, Setting.secret.is_(False))
        )
    return row.value if row is not None else default


async def get_user_secret(owner_id: str, key: str, env_value: str = "") -> str:
    """Resolve a configured environment secret or decrypt the owner-scoped copy."""

    if env_value.strip():
        return env_value
    async with SessionFactory() as session:
        row = await session.scalar(
            select(Setting).where(Setting.owner_id == owner_id, Setting.key == key, Setting.secret.is_(True))
        )
    return decrypt_secret(row.value) if row is not None else ""
