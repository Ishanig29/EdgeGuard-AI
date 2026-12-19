import { useCallback, useEffect, useState } from "react";

type Status = {
  status: string;
  incidents_total: number;
  pending_approvals: number;
  by_class: Record<string, number>;
  esp32: { mode: string; connected: boolean; note?: string; error?: string };
  model_loaded: boolean;
};

type Incident = {
  id: string;
  predicted_class: string;
  confidence: number;
  severity: string;
  inference_ms: number;
  explanation: string;
  explanation_source: string;
  recommendation: string;
  status: string;
  source: string;
  timestamp: number;
  requires_approval: boolean;
};

type ModelMetric = {
  params?: number;
  size_bytes?: number;
  accuracy: number;
  macro_f1: number;
  latency_ms_per_sample: number;
};

type Metrics = { dataset: string; models: Record<string, ModelMetric> };

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  const r = await fetch(path, init);
  if (!r.ok) throw new Error(`${path} returned ${r.status}`);
  return (await r.json()) as T;
}

const SEV_CLASS: Record<string, string> = { none: "ok", low: "ok", high: "warn", critical: "bad" };

export default function App() {
  const [status, setStatus] = useState<Status | null>(null);
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [metrics, setMetrics] = useState<Metrics | null>(null);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    try {
      const [s, i] = await Promise.all([
        call<Status>("/api/status"),
        call<Incident[]>("/api/incidents"),
      ]);
      setStatus(s);
      setIncidents(i);
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }, []);

  useEffect(() => {
    refresh();
    call<Metrics>("/api/metrics").then(setMetrics).catch(() => setMetrics(null));
    const timer = setInterval(refresh, 3000);
    return () => clearInterval(timer);
  }, [refresh]);

  const simulate = async () => {
    await call("/api/simulate", { method: "POST" });
    refresh();
  };

  const decide = async (id: string, approved: boolean) => {
    await call(`/api/incidents/${id}/decision`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ approved }),
    });
    refresh();
  };

  const threats = incidents.filter((i) => i.predicted_class !== "benign");
  const models = metrics ? Object.entries(metrics.models) : [];
  const sizeOf = (m: ModelMetric) => m.size_bytes ?? (m.params ?? 0) * 4;
  const maxSize = Math.max(1, ...models.map(([, m]) => sizeOf(m)));
  const maxLatency = Math.max(1e-9, ...models.map(([, m]) => m.latency_ms_per_sample));

  return (
    <>
      <header>
        <div><strong>EdgeGuard AI</strong> <small>edge intelligence &amp; IoT threat detection</small></div>
        <button className="primary" onClick={simulate}>Simulate event (synthetic)</button>
      </header>
      <main>
        {error && <p className="bad">Backend unreachable: {error}. Start it with uvicorn backend.app:app --port 8000.</p>}

        <div className="grid">
          <div className="card">
            <h2>Security status</h2>
            <div className={`big ${status?.status === "alert" ? "bad" : "ok"}`}>
              {status ? (status.status === "alert" ? "ALERT" : "Monitoring") : "—"}
            </div>
            <div className="muted">{status?.pending_approvals ?? 0} pending approval(s)</div>
          </div>
          <div className="card">
            <h2>ESP32 link</h2>
            <div className={`big ${status?.esp32.connected ? "ok" : "warn"}`}>
              {status ? (status.esp32.connected ? "Connected" : "Not connected") : "—"}
            </div>
            <div className="muted">Mode: {status?.esp32.mode ?? "—"}</div>
            {status?.esp32.note && <div className="muted">{status.esp32.note}</div>}
            {status?.esp32.error && <div className="bad">{status.esp32.error}</div>}
          </div>
          <div className="card">
            <h2>Events by class</h2>
            {status && Object.keys(status.by_class).length > 0 ? (
              Object.entries(status.by_class).map(([c, n]) => (
                <div key={c}>{c}: <strong>{n}</strong></div>
              ))
            ) : (
              <div className="muted">No events yet</div>
            )}
          </div>
        </div>

        <div className="card" style={{ marginBottom: 18 }}>
          <h2>Detected threats &amp; AI explanations</h2>
          {threats.length === 0 ? (
            <div className="muted">No threats detected in this session.</div>
          ) : (
            <table>
              <thead>
                <tr><th>ID</th><th>Class</th><th>Confidence</th><th>Severity</th><th>Explanation</th><th>Recommended response</th><th>Status</th></tr>
              </thead>
              <tbody>
                {threats.map((t) => (
                  <tr key={t.id}>
                    <td>{t.id}<div className="muted">{t.source}</div></td>
                    <td><span className="tag">{t.predicted_class}</span></td>
                    <td>{(t.confidence * 100).toFixed(1)}%</td>
                    <td className={SEV_CLASS[t.severity] ?? ""}>{t.severity}</td>
                    <td>{t.explanation}<div className="muted">source: {t.explanation_source}</div></td>
                    <td>{t.recommendation}</td>
                    <td>
                      {t.status}
                      {t.status === "pending_approval" && (
                        <div style={{ marginTop: 6, display: "flex", gap: 6 }}>
                          <button className="approve" onClick={() => decide(t.id, true)}>Approve</button>
                          <button className="reject" onClick={() => decide(t.id, false)}>Reject</button>
                        </div>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>

        <div className="card" style={{ marginBottom: 18 }}>
          <h2>Model evaluation &amp; size / latency comparison</h2>
          {metrics ? (
            <>
              <div className="muted" style={{ marginBottom: 8 }}>{metrics.dataset}</div>
              <table>
                <thead>
                  <tr><th>Model</th><th>Accuracy</th><th>Macro F1</th><th>Size</th><th>Size bar</th><th>Latency (ms/sample)</th><th>Latency bar</th></tr>
                </thead>
                <tbody>
                  {models.map(([name, m]) => (
                    <tr key={name}>
                      <td>{name}</td>
                      <td>{m.accuracy.toFixed(3)}</td>
                      <td>{m.macro_f1.toFixed(3)}</td>
                      <td>{sizeOf(m).toLocaleString()} {m.size_bytes ? "B" : "B (params×4)"}</td>
                      <td style={{ width: 140 }}><div className="bar"><div style={{ width: `${(sizeOf(m) / maxSize) * 100}%` }} /></div></td>
                      <td>{m.latency_ms_per_sample.toFixed(4)}</td>
                      <td style={{ width: 140 }}><div className="bar"><div style={{ width: `${(m.latency_ms_per_sample / maxLatency) * 100}%` }} /></div></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </>
          ) : (
            <div className="muted">No metrics yet. Run <code>python -m ml.train</code>.</div>
          )}
        </div>

        <div className="card">
          <h2>Recent incidents</h2>
          <table>
            <thead><tr><th>Time</th><th>Class</th><th>Confidence</th><th>Inference (ms)</th><th>Source</th><th>Status</th></tr></thead>
            <tbody>
              {incidents.slice(0, 20).map((i) => (
                <tr key={i.id}>
                  <td>{new Date(i.timestamp * 1000).toLocaleTimeString()}</td>
                  <td>{i.predicted_class}</td>
                  <td>{(i.confidence * 100).toFixed(1)}%</td>
                  <td>{i.inference_ms.toFixed(3)}</td>
                  <td>{i.source}</td>
                  <td>{i.status}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </main>
    </>
  );
}
