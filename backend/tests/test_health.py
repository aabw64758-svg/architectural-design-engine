from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.config import Settings
from app.main import create_app


def test_health_uses_postgresql() -> None:
    with TestClient(create_app()) as client:
        response = client.get("/api/v1/health")
        assert response.status_code == 200
        assert response.json() == {"status": "ready", "database": "up"}
        assert response.headers["cache-control"] == "no-store"

        with client.app.state.db_engine.connect() as connection:
            version = connection.execute(text("SHOW server_version_num")).scalar_one()
            assert int(version) >= 150000


def test_health_returns_safe_503_when_connection_is_unavailable(monkeypatch) -> None:
    monkeypatch.setenv("POSTGRES_HOST", "127.0.0.1")
    monkeypatch.setenv("POSTGRES_PORT", "1")
    monkeypatch.setenv("POSTGRES_PASSWORD", "test-only")
    with TestClient(create_app(Settings(_env_file=None))) as client:
        response = client.get("/api/v1/health")
        assert response.status_code == 503
        assert response.json() == {"status": "unavailable", "database": "down"}
        assert response.headers["cache-control"] == "no-store"


def test_openapi_documents_both_health_responses() -> None:
    settings = Settings(postgres_password="test-only", _env_file=None)
    with TestClient(create_app(settings)) as client:
        assert client.get("/docs").status_code == 200
        response = client.get("/openapi.json")
        assert response.status_code == 200
        health = response.json()["paths"]["/api/v1/health"]["get"]
        assert set(health["responses"]) == {"200", "503"}
