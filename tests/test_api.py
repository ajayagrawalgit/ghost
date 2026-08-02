"""Integration tests for FastAPI REST API endpoints."""

from fastapi.testclient import TestClient

from backend.app.main import app

client = TestClient(app)


def test_health_endpoint() -> None:
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "healthy"
    assert data["runtime_version"] == "1.0.0"


def test_execute_endpoint() -> None:
    payload = {
        "raw_text": "Emergency school closure due to heavy rain tomorrow",
        "media_type": "text",
        "metadata": {
            "source_app": "SMS",
            "sender_id": "school_admin",
            "sender_name": "School Admin",
        },
        "user_id": "usr_parent_99",
    }
    res = client.post("/api/v1/execute", json=payload)
    assert res.status_code == 200
    bundle = res.json()
    assert "bundle_id" in bundle
    assert bundle["decision_dna"]["decision"] in ["notify", "digest", "mute"]


def test_analytics_endpoint() -> None:
    res = client.get("/api/v1/analytics")
    assert res.status_code == 200
    metrics = res.json()
    assert "total_executions" in metrics
    assert "notify_rate" in metrics
