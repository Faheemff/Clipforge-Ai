"""End-to-end tests for first-run setup and local sessions."""

from collections.abc import AsyncIterator

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.api.deps import get_session
from app.db.base import Base
from app.main import app


@pytest.fixture
async def client() -> AsyncIterator[AsyncClient]:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", poolclass=StaticPool)
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async def prepare() -> None:
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)

    async def override_session() -> AsyncIterator[AsyncSession]:
        async with factory() as session:
            yield session

    await prepare()
    app.dependency_overrides[get_session] = override_session
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
        await engine.dispose()


async def test_account_setup_login_and_logout(client: AsyncClient) -> None:
    assert (await client.get("/api/v1/auth/status")).json() == {"setup_required": True}
    setup = await client.post(
        "/api/v1/auth/setup",
        json={"username": "studio_owner", "password": "A-secure-password-214!"},
    )
    assert setup.status_code == 201
    assert setup.json()["username"] == "studio_owner"
    assert setup.headers["set-cookie"].startswith("clipforge_session=")
    assert "httponly" in setup.headers["set-cookie"].lower()
    assert (await client.get("/api/v1/auth/me")).json()["id"] == setup.json()["id"]
    assert (
        await client.post(
            "/api/v1/auth/setup",
            json={"username": "other", "password": "Other-secure-password-22!"},
        )
    ).status_code == 409

    assert (await client.post("/api/v1/auth/logout")).status_code == 204
    assert (await client.get("/api/v1/auth/me")).status_code == 401
    login = await client.post(
        "/api/v1/auth/login",
        json={"username": "studio_owner", "password": "A-secure-password-214!"},
    )
    assert login.status_code == 200
    assert (await client.get("/api/v1/auth/me")).status_code == 200
    rejected_job = await client.post(
        "/api/v1/jobs",
        json={"source_url": "https://youtu.be/dQw4w9WgXcQ", "consent": False},
    )
    assert rejected_job.status_code == 400


async def test_password_length_is_validated(client: AsyncClient) -> None:
    response = await client.post("/api/v1/auth/setup", json={"username": "owner", "password": "short"})

    assert response.status_code == 422
