import pytest
from fastapi.testclient import TestClient

from backend.app import MODEL_PATH, app
from ml.data import CLASSES, N_FEATURES

client = TestClient(app)


def test_health():
    assert client.get("/api/health").json() == {"ok": True}


def test_status_shape():
    body = client.get("/api/status").json()
    for key in ("status", "incidents_total", "pending_approvals", "esp32", "model_loaded"):
        assert key in body
    assert body["esp32"]["mode"] in ("simulated", "serial")


def test_rejects_wrong_feature_length():
    r = client.post("/api/events", json={"features": [0.1, 0.2]})
    assert r.status_code == 422


@pytest.mark.skipif(not MODEL_PATH.exists(), reason="run python -m ml.train first")
def test_simulate_classifies_and_routes():
    body = client.post("/api/simulate").json()
    assert body["predicted_class"] in CLASSES
    assert body["severity"] in ("none", "low", "high", "critical")
    assert body["source"] == "simulator"


@pytest.mark.skipif(not MODEL_PATH.exists(), reason="run python -m ml.train first")
def test_event_post_returns_probabilities():
    body = client.post("/api/events", json={"features": [0.0] * N_FEATURES}).json()
    assert abs(sum(body["probabilities"].values()) - 1.0) < 0.05
