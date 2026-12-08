
import pytest
from fastapi.testclient import TestClient

import api.database as database
from api.main import app


@pytest.fixture
def client(tmp_path, monkeypatch):
    test_db = tmp_path / "test_sentinel.db"
    monkeypatch.setattr(database, "DB_PATH", test_db)

    with TestClient(app) as test_client:
        yield test_client


def test_health(client):
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_create_event(client):
    payload = {
        "ts": "2026-12-08T18:00:00Z",
        "device_id": "temp-01",
        "attack_type": "flood",
        "rule_score": 0.85,
        "ml_score": 0.90,
        "risk_level": "high",
        "message": "Test event"
    }

    response = client.post("/api/events", json=payload)

    assert response.status_code == 200
    assert response.json()["message"] == "Event created successfully"


def test_get_devices(client):
    payload = {
        "ts": "2026-12-08T18:00:00Z",
        "device_id": "lock-01",
        "risk_level": "low"
    }

    client.post("/api/events", json=payload)

    response = client.get("/api/devices")

    assert response.status_code == 200
    assert response.json()[0]["id"] == "lock-01"
    assert response.json()[0]["type"] == "lock"


def test_get_events(client):
    payload = {
        "ts": "2026-12-08T18:00:00Z",
        "device_id": "temp-01",
        "attack_type": "flood",
        "risk_level": "high"
    }

    client.post("/api/events", json=payload)

    response = client.get("/api/events")

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["attack_type"] == "flood"


def test_event_risk_filter(client):
    payload = {
        "ts": "2026-12-08T18:00:00Z",
        "device_id": "temp-01",
        "risk_level": "high"
    }

    client.post("/api/events", json=payload)

    response = client.get("/api/events?risk=high")

    assert response.status_code == 200
    assert len(response.json()) == 1


def test_stats(client):
    payload = {
        "ts": "2026-12-08T18:00:00Z",
        "device_id": "temp-01",
        "risk_level": "high"
    }

    client.post("/api/events", json=payload)

    response = client.get("/api/stats")
    data = response.json()

    assert response.status_code == 200
    assert data["total_devices"] == 1
    assert data["total_events"] == 1
    assert data["risk_counts"]["high"] == 1


def test_invalid_risk_level(client):
    payload = {
        "ts": "2026-12-08T18:00:00Z",
        "device_id": "temp-01",
        "risk_level": "critical"
    }

    response = client.post("/api/events", json=payload)

    assert response.status_code == 422
