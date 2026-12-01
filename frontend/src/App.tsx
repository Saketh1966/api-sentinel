import { useEffect, useState } from 'react';
import { Activity, AlertTriangle, ShieldAlert } from 'lucide-react';

interface Dashboard {
  total_spans: number;
  error_count: number;
  availability_pct: number;
  slo_target_pct: number;
  error_budget_remaining_pct: number;
  p50_ms: number;
  p95_ms: number;
  p99_ms: number;
  open_incidents: number;
  services: { service: string; requests: number; error_rate_pct: number; uptime_pct: number; p95_ms: number }[];
  latency_series: { idx: number; duration_ms: number; error: boolean }[];
}

interface RCA {
  incident_id: string;
  root_cause_service: string;
  summary: string;
  evidence_logs: string[];
  remediation: string[];
}

export default function App() {
  const [dash, setDash] = useState<Dashboard | null>(null);
  const [rca, setRca] = useState<RCA | null>(null);

  useEffect(() => {
    void Promise.all([
      fetch('/api/v1/dashboard').then((r) => r.json()),
      fetch('/api/v1/rca').then((r) => r.json()),
    ]).then(([d, r]) => {
      setDash(d);
      setRca(r);
    });
  }, []);

  const maxLat = Math.max(50, ...(dash?.latency_series.map((x) => x.duration_ms) ?? [50]));

  return (
    <div className="shell">
      <header className="topbar">
        <div className="brand">
          <div className="brand-mark"><ShieldAlert size={19} /></div>
          <div>
            <h1>API Sentinel</h1>
            <p>Uptime &amp; SLA Monitoring · Z-Score Anomaly Detection · Distributed Tracing · Automated RCA</p>
          </div>
        </div>
        <span className="badge warn">Simulated Service Telemetry (Demo)</span>
      </header>

      {dash && (
        <>
          <div className="kpi-grid">
            <div className="card"><div className="kpi-label">Availability / SLO ({dash.slo_target_pct}%)</div><div className="kpi-val">{dash.availability_pct}%</div></div>
            <div className="card"><div className="kpi-label">P50 / P95 / P99 Latency</div><div className="kpi-val">{dash.p50_ms} / {dash.p95_ms} / {dash.p99_ms} ms</div></div>
            <div className="card"><div className="kpi-label">Open Incidents</div><div className="kpi-val">{dash.open_incidents}</div></div>
            <div className="card"><div className="kpi-label">Ingested Spans</div><div className="kpi-val">{dash.total_spans}</div></div>
          </div>

          <div className="grid-2">
            <div className="card">
              <strong style={{ display: 'flex', alignItems: 'center', gap: 6, marginBottom: 8 }}>
                <Activity size={15} /> Edge Latency &amp; Anomaly Stream (Red = 5xx Spike)
              </strong>
              <div className="bars">
                {dash.latency_series.map((pt) => (
                  <div
                    key={pt.idx}
                    className={`bar ${pt.error ? 'err' : ''}`}
                    style={{ height: `${Math.max(8, Math.round((pt.duration_ms / maxLat) * 100))}%` }}
                    title={`${pt.duration_ms} ms`}
                  />
                ))}
              </div>
            </div>

            <div className="card">
              <strong style={{ display: 'flex', alignItems: 'center', gap: 6, marginBottom: 8 }}>
                <AlertTriangle size={15} color="#ef4444" /> Root Cause Investigation Assistant
              </strong>
              {rca && (
                <div style={{ fontSize: 13 }}>
                  <p style={{ marginTop: 0 }}>
                    Suspect Service: <span className="badge err mono">{rca.root_cause_service}</span>
                  </p>
                  <p>{rca.summary}</p>
                  <div className="mono" style={{ fontSize: 12, background: 'var(--surface-2)', padding: 8, borderRadius: 6 }}>
                    {rca.evidence_logs[0] ?? 'No error logs'}
                  </div>
                </div>
              )}
            </div>
          </div>

          <div className="card">
            <strong>Service Health &amp; SLA Breakdown</strong>
            <table>
              <thead><tr><th>Service</th><th>Requests</th><th>Uptime</th><th>Error Rate</th><th>P95 Latency</th></tr></thead>
              <tbody>
                {dash.services.map((s) => (
                  <tr key={s.service}>
                    <td className="mono">{s.service}</td>
                    <td className="mono">{s.requests}</td>
                    <td className="mono">{s.uptime_pct}%</td>
                    <td><span className={`badge ${s.error_rate_pct > 2 ? 'err' : 'ok'}`}>{s.error_rate_pct}%</span></td>
                    <td className="mono">{s.p95_ms} ms</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
}
