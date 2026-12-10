from fastapi.testclient import TestClient

from app.main import app


def test_health_reports_api_ready() -> None:
    response = TestClient(app).get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "api"}


def test_system_check_does_not_expose_secret_values() -> None:
    response = TestClient(app).get("/api/v1/system/check")

    assert response.status_code == 200
    assert "APP_SECRET_KEY" not in response.text
    assert "S3_SECRET_KEY" not in response.text
