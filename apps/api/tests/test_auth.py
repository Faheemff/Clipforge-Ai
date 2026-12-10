"""End-to-end tests for first-run setup and local sessions."""

import asyncio
from collections.abc import AsyncIterator, Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.api.deps import get_session
from app.db.base import Base
from app.main import app


@pytest.fixture
def client(tmp_path) -> Iterator[TestClient]:
    database = tmp_path / "auth-test.sqlite3"
    engine = create_async_engine(f"sqlite+aiosqlite:///{database}")
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async def prepare() -> None:
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)

    async def override_session() -> AsyncIterator[AsyncSession]:
        async with factory() as session:
            yield session

    asyncio.run(prepare())
    app.dependency_overrides[get_session] = override_session
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
        asyncio.run(engine.dispose())


def test_account_setup_login_and_logout(client: TestClient) -> None:
    assert client.get("/api/v1/auth/status").json() == {"setup_required": True}
    setup = client.post(
        "/api/v1/auth/setup",
        json={"username": "studio_owner", "password": "A-secure-password-214!"},
    )
    assert setup.status_code == 201
    assert setup.json()["username"] == "studio_owner"
    assert setup.headers["set-cookie"].startswith("clipforge_session=")
    assert "httponly" in setup.headers["set-cookie"].lower()
    assert client.get("/api/v1/auth/me").json()["id"] == setup.json()["id"]
    assert client.post("/api/v1/auth/setup", json={"username": "other", "password": "Other-secure-password-22!"}).status_code == 409

    assert client.post("/api/v1/auth/logout").status_code == 204
    assert client.get("/api/v1/auth/me").status_code == 401
    login = client.post("/api/v1/auth/login", json={"username": "studio_owner", "password": "A-secure-password-214!"})
    assert login.status_code == 200
    assert client.get("/api/v1/auth/me").status_code == 200
    rejected_job = client.post(
        "/api/v1/jobs",
        json={"source_url": "https://youtu.be/dQw4w9WgXcQ", "consent": False},
    )
    assert rejected_job.status_code == 400


def test_password_length_is_validated(client: TestClient) -> None:
    response = client.post("/api/v1/auth/setup", json={"username": "owner", "password": "short"})

    assert response.status_code == 422
