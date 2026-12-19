"""EdgeGuard response workflow (LangGraph).

Nodes: receive -> analyse -> recommend -> [approval gate | auto-complete].
analyse calls a local SLM (llama.cpp server, EDGEGUARD_SLM_URL) when set and
reachable; otherwise it uses a deterministic template (labelled as fallback).
"""
import json
import os
import urllib.request
from typing import Optional, TypedDict

from langgraph.graph import END, StateGraph

SEVERITY = {"benign": "none", "scan": "low", "flood": "high", "c2_beacon": "critical"}
TEMPLATES = {
    "benign": "No action required.",
    "scan": "Scanning pattern detected; check which services are exposed.",
    "flood": "Volumetric flood pattern; rate-limit or block the source.",
    "c2_beacon": "Periodic outbound beacon pattern; isolate the device and investigate.",
}
RECOMMENDATIONS = {
    "benign": "Log and keep monitoring.",
    "scan": "Block the source address at the gateway for one hour and review open ports.",
    "flood": "Rate-limit the source and isolate the affected device.",
    "c2_beacon": "Isolate the device from the network and start incident response.",
}


class IncidentState(TypedDict, total=False):
    event: dict
    severity: str
    explanation: str
    explanation_source: str
    recommendation: str
    requires_approval: bool
    status: str


def receive(state: IncidentState) -> dict:
    cls = state["event"]["predicted_class"]
    return {"severity": SEVERITY.get(cls, "unknown"), "status": "received"}


def _slm_explain(cls: str, confidence: float) -> str:
    url = os.getenv("EDGEGUARD_SLM_URL")
    if not url:
        raise RuntimeError("no local SLM configured")
    prompt = (f"Explain briefly for a security analyst: traffic classified as {cls} "
              f"with confidence {confidence:.2f}.")
    body = json.dumps({"prompt": prompt, "n_predict": 120}).encode()
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=5) as r:
        return json.loads(r.read())["content"].strip()


def analyse(state: IncidentState) -> dict:
    ev = state["event"]
    cls, conf = ev["predicted_class"], ev["confidence"]
    try:
        text, source = _slm_explain(cls, conf), "local_slm"
    except Exception:
        text = f"Classifier labelled this traffic {cls} (confidence {conf:.2f}). {TEMPLATES.get(cls, '')}"
        source = "deterministic_fallback"
    return {"explanation": text, "explanation_source": source, "status": "analysed"}


def recommend(state: IncidentState) -> dict:
    cls = state["event"]["predicted_class"]
    return {"recommendation": RECOMMENDATIONS.get(cls, "Review manually."), "status": "recommended"}


def approval(state: IncidentState) -> dict:
    return {"requires_approval": True, "status": "pending_approval"}


def route(state: IncidentState) -> str:
    return "approval" if state.get("severity") in ("high", "critical") else "auto"


def build_graph():
    g = StateGraph(IncidentState)
    g.add_node("receive", receive)
    g.add_node("analyse", analyse)
    g.add_node("recommend", recommend)
    g.add_node("approval", approval)
    g.set_entry_point("receive")
    g.add_edge("receive", "analyse")
    g.add_edge("analyse", "recommend")
    g.add_conditional_edges("recommend", route, {"approval": "approval", "auto": END})
    g.add_edge("approval", END)
    return g.compile()


GRAPH = build_graph()


def run_incident(event: dict) -> dict:
    return GRAPH.invoke({"event": event})


def resolve(incident: dict, approved: bool) -> dict:
    """Human decision applied after the approval gate."""
    return {"approved": approved, "status": "approved" if approved else "rejected"}
