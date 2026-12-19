"""EdgeGuard FastAPI backend: classify -> agent workflow -> human gate -> ESP32 alert."""
import pathlib
import time
import uuid
from collections import Counter, deque

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from agent.graph import resolve, run_incident
from backend.serial_link import make_link
from ml.data import CLASSES, N_FEATURES, sample_event
from ml.inference import TFLiteClassifier

ROOT = pathlib.Path(__file__).resolve().parent.parent
MODEL_PATH = ROOT / "ml" / "artifacts" / "student_int8.tflite"
METRICS_PATH = ROOT / "ml" / "artifacts" / "metrics.json"

app = FastAPI(title="EdgeGuard AI", version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173"],
                   allow_methods=["*"], allow_headers=["*"])

_state = {"clf": None, "link": make_link(), "incidents": deque(maxlen=500)}


class EventIn(BaseModel):
    features: list[float] = Field(min_length=N_FEATURES, max_length=N_FEATURES)


class Decision(BaseModel):
    approved: bool


def get_clf() -> TFLiteClassifier:
    if _state["clf"] is None:
        if not MODEL_PATH.exists():
            raise HTTPException(503, "Model not found. Run: python -m ml.train")
        _state["clf"] = TFLiteClassifier(MODEL_PATH)
    return _state["clf"]


def record(features: list[float], source: str) -> dict:
    idx, probs, ms = get_clf().predict_one(features)
    cls = CLASSES[idx]
    event = {
        "id": uuid.uuid4().hex[:12],
        "predicted_class": cls,
        "confidence": round(float(probs[idx]), 4),
        "probabilities": {c: round(float(p), 4) for c, p in zip(CLASSES, probs)},
        "inference_ms": round(ms, 4),
        "source": source,
        "timestamp": time.time(),
    }
    result = run_incident(event)
    inc = {
        **event,
        "severity": result["severity"],
        "explanation": result["explanation"],
        "explanation_source": result["explanation_source"],
        "recommendation": result["recommendation"],
        "requires_approval": result.get("requires_approval", False),
        "status": result["status"],
        "approved": None,
    }
    if cls != "benign" and not inc["requires_approval"]:
        inc["esp32_message"] = _state["link"].send_alert(cls, inc["severity"])
    _state["incidents"].appendleft(inc)
    return inc


def _find(incident_id: str):
    return next((i for i in _state["incidents"] if i["id"] == incident_id), None)


@app.get("/api/health")
def health():
    return {"ok": True}


@app.get("/api/status")
def status():
    incidents = list(_state["incidents"])
    pending = sum(1 for i in incidents if i["status"] == "pending_approval")
    return {
        "status": "alert" if pending else "monitoring",
        "incidents_total": len(incidents),
        "pending_approvals": pending,
        "by_class": dict(Counter(i["predicted_class"] for i in incidents)),
        "esp32": _state["link"].status(),
        "model_loaded": MODEL_PATH.exists(),
    }


@app.get("/api/incidents")
def incidents(limit: int = 100):
    return list(_state["incidents"])[:limit]


@app.post("/api/events")
def post_event(body: EventIn):
    return record(body.features, source="api")


@app.post("/api/simulate")
def simulate():
    """SIMULATED event: synthetic features from ml/data.py, not captured traffic."""
    features, _label = sample_event()
    return record(features, source="simulator")


@app.post("/api/incidents/{incident_id}/decision")
def decide(incident_id: str, body: Decision):
    inc = _find(incident_id)
    if inc is None:
        raise HTTPException(404, "unknown incident")
    if inc["status"] != "pending_approval":
        raise HTTPException(409, f"incident is {inc['status']}")
    update = resolve(inc, body.approved)
    inc.update({"approved": body.approved, "status": update["status"]})
    if body.approved:
        inc["esp32_message"] = _state["link"].send_alert(inc["predicted_class"], inc["severity"])
    return inc


@app.get("/api/metrics")
def metrics():
    if not METRICS_PATH.exists():
        raise HTTPException(404, "No metrics yet. Run: python -m ml.train")
    import json
    return json.loads(METRICS_PATH.read_text())
