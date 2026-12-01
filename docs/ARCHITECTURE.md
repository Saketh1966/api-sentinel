# System Architecture — API Sentinel
```text
Telemetry Ingest (OTLP-style Spans, Structured Logs, Health Probes)
        │
        ▼
Observability Engine (sentinel.py)
  ├── Endpoint Uptime & SLA Error-Budget Calculator (99.9% SLO)
  ├── Rolling Z-Score & EWMA Latency/Error Anomaly Detector
  ├── Service Dependency Graph & Trace Waterfall Store
  └── Automated RCA Assistant (Correlates failing spans + error logs + upstream outages)
        │
        ▼
FastAPI + Prometheus /metrics + React/TypeScript Incident Dashboard
```
