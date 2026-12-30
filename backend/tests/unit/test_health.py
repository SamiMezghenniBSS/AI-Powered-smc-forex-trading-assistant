from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_endpoint() -> None:
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_application_starts_without_an_mt5_connection() -> None:
    with TestClient(app) as startup_client:
        response = startup_client.get("/api/v1/health")

    assert response.status_code == 200
