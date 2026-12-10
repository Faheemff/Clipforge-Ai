"""API health route checks."""

from httpx import ASGITransport, AsyncClient

from app.main import app


async def test_health_reports_api_ready() -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "api"}


async def test_system_check_requires_a_local_session() -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/api/v1/system/check")

    assert response.status_code == 401
    assert "APP_SECRET_KEY" not in response.text
    assert "S3_SECRET_KEY" not in response.text
