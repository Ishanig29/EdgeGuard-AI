import pytest

from agent.graph import resolve, run_incident


@pytest.fixture(autouse=True)
def no_slm(monkeypatch):
    monkeypatch.delenv("EDGEGUARD_SLM_URL", raising=False)


def _ev(cls):
    return {"id": "t", "predicted_class": cls, "confidence": 0.9}


def test_benign_is_none_and_auto():
    out = run_incident(_ev("benign"))
    assert out["severity"] == "none"
    assert not out.get("requires_approval", False)


def test_low_severity_auto_completes():
    out = run_incident(_ev("scan"))
    assert out["severity"] == "low"
    assert not out.get("requires_approval", False)


def test_high_severity_requires_human_approval():
    out = run_incident(_ev("flood"))
    assert out["requires_approval"] is True
    assert out["status"] == "pending_approval"


def test_deterministic_fallback_without_slm():
    out = run_incident(_ev("c2_beacon"))
    assert out["explanation_source"] == "deterministic_fallback"
    assert out["severity"] == "critical"
    assert "isolate" in out["recommendation"].lower()


def test_resolve_records_decision():
    assert resolve({}, True)["status"] == "approved"
    assert resolve({}, False)["status"] == "rejected"
