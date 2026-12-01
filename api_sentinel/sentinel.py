"""Core observability store, anomaly detection, SLA tracking, distributed traces, and RCA engine."""

from __future__ import annotations

import time
import uuid
from typing import Any

import numpy as np
from prometheus_client import CollectorRegistry, Counter, Histogram, generate_latest
from pydantic import BaseModel, Field


class SpanInput(BaseModel):
    trace_id: str | None = None
    service: str
    endpoint: str
    status_code: int = 200
    duration_ms: float = Field(gt=0.0)
    parent_service: str | None = None
    error_log: str | None = None


class AlertRuleInput(BaseModel):
    name: str
    metric: str = "p95_latency_ms"  # "p95_latency_ms" | "error_rate_pct"
    threshold: float
    severity: str = "high"


class IncidentUpdateInput(BaseModel):
    status: str  # "open" | "acknowledged" | "resolved"
    notes: str = ""


class SentinelEngine:
    def __init__(self, slo_target_pct: float = 99.9) -> None:
        self.slo_target_pct = slo_target_pct
        self.spans: list[dict[str, Any]] = []
        self.incidents: list[dict[str, Any]] = []
        self.alert_rules: list[dict[str, Any]] = [
            {"id": "rule-lat", "name": "High P95 Latency > 250ms", "metric": "p95_latency_ms", "threshold": 250.0, "severity": "high"},
            {"id": "rule-err", "name": "Error Rate > 5%", "metric": "error_rate_pct", "threshold": 5.0, "severity": "critical"},
        ]
        self.registry = CollectorRegistry()
        self.req_counter = Counter("sentinel_spans_total", "Ingested spans", ["service", "status"], registry=self.registry)
        self.lat_hist = Histogram("sentinel_duration_ms", "Span latency ms", ["service"], registry=self.registry)
        self._seed_demo_telemetry()

    def _seed_demo_telemetry(self) -> None:
        """Seed realistic synthetic microservices trace & anomaly telemetry (explicitly synthetic)."""
        rng = np.random.default_rng(7)
        now = time.time()
        services = [
            ("api-gateway", "/v1/checkout", None, 22.0),
            ("auth-service", "/verify", "api-gateway", 14.0),
            ("orders-service", "/create", "api-gateway", 38.0),
            ("payments-db", "/query", "orders-service", 18.0),
        ]
        for i in range(45):
            tid = f"trace-{1000 + i}"
            is_spike = i in {32, 33, 34, 38}
            for svc, ep, parent, base in services:
                lat = float(base + rng.normal(0, 4.0))
                status = 200
                err_log = None
                if is_spike and svc in {"payments-db", "orders-service", "api-gateway"}:
                    lat = 420.0 + float(rng.uniform(40, 180)) if svc == "payments-db" else 460.0
                    status = 503 if svc != "auth-service" else 200
                    if svc == "payments-db":
                        err_log = "ConnectionPoolExhausted: timeout waiting 400ms for primary replica"
                    elif svc == "orders-service":
                        err_log = "Upstream 503 from payments-db /query"
                self.record_span(
                    SpanInput(
                        trace_id=tid,
                        service=svc,
                        endpoint=ep,
                        status_code=status,
                        duration_ms=round(max(2.0, lat), 2),
                        parent_service=parent,
                        error_log=err_log,
                    ),
                    timestamp=now - (45 - i) * 10,
                )

    def record_span(self, span: SpanInput, timestamp: float | None = None) -> dict[str, Any]:
        ts = timestamp or time.time()
        rec = {
            "span_id": uuid.uuid4().hex[:10],
            "trace_id": span.trace_id or f"trace-{uuid.uuid4().hex[:8]}",
            "timestamp": ts,
            "service": span.service,
            "endpoint": span.endpoint,
            "status_code": span.status_code,
            "duration_ms": span.duration_ms,
            "parent_service": span.parent_service,
            "error_log": span.error_log,
        }
        self.spans.append(rec)
        self.req_counter.labels(service=span.service, status=str(span.status_code)).inc()
        self.lat_hist.labels(service=span.service).observe(span.duration_ms)
        self._evaluate_alerts_and_anomalies(rec)
        return rec

    def _evaluate_alerts_and_anomalies(self, latest: dict[str, Any]) -> None:
        svc_spans = [s for s in self.spans if s["service"] == latest["service"]]
        if len(svc_spans) >= 10:
            lats = np.array([s["duration_ms"] for s in svc_spans[-25:]])
            mean, std = float(np.mean(lats[:-1])), float(np.std(lats[:-1], ddof=1))
            z = (latest["duration_ms"] - mean) / max(1e-6, std)
            if z >= 2.8 or latest["status_code"] >= 500:
                existing = next((i for i in self.incidents if i["service"] == latest["service"] and i["status"] == "open"), None)
                if not existing:
                    self.incidents.insert(
                        0,
                        {
                            "incident_id": f"INC-{len(self.incidents) + 101}",
                            "service": latest["service"],
                            "severity": "critical" if latest["status_code"] >= 500 else "high",
                            "status": "open",
                            "trigger": f"Z-score={round(z, 2)} / HTTP {latest['status_code']} on {latest['endpoint']}",
                            "created_at": latest["timestamp"],
                            "notes": "",
                        },
                    )

    def dashboard_summary(self) -> dict[str, Any]:
        total = len(self.spans)
        errors = sum(1 for s in self.spans if s["status_code"] >= 500)
        avail_pct = round((1.0 - errors / max(1, total)) * 100.0, 3)
        budget_allowed_err = (100.0 - self.slo_target_pct) / 100.0 * max(1, total)
        budget_remaining_pct = round(max(0.0, (budget_allowed_err - errors) / max(0.1, budget_allowed_err) * 100.0), 1)

        lats = sorted(s["duration_ms"] for s in self.spans) or [0.0]
        p50 = round(lats[len(lats) // 2], 2)
        p95 = round(lats[min(len(lats) - 1, int(0.95 * len(lats)))], 2)
        p99 = round(lats[min(len(lats) - 1, int(0.99 * len(lats)))], 2)

        by_service: dict[str, dict[str, Any]] = {}
        edges: set[tuple[str, str]] = set()
        for s in self.spans:
            ent = by_service.setdefault(
                s["service"],
                {"service": s["service"], "requests": 0, "errors": 0, "latencies": [], "uptime_pct": 100.0},
            )
            ent["requests"] += 1
            if s["status_code"] >= 500:
                ent["errors"] += 1
            ent["latencies"].append(s["duration_ms"])
            if s["parent_service"]:
                edges.add((s["parent_service"], s["service"]))

        service_rows = []
        for v in by_service.values():
            sl = sorted(v["latencies"])
            service_rows.append(
                {
                    "service": v["service"],
                    "requests": v["requests"],
                    "error_rate_pct": round(v["errors"] / v["requests"] * 100.0, 2),
                    "uptime_pct": round((1.0 - v["errors"] / v["requests"]) * 100.0, 2),
                    "p95_ms": round(sl[min(len(sl) - 1, int(0.95 * len(sl)))], 2),
                }
            )

        # Time-series anomaly points for api-gateway
        gw_series = [
            {"idx": idx, "duration_ms": s["duration_ms"], "error": s["status_code"] >= 500}
            for idx, s in enumerate([x for x in self.spans if x["service"] == "api-gateway"][-45:])
        ]

        return {
            "is_simulated": True,
            "total_spans": total,
            "error_count": errors,
            "availability_pct": avail_pct,
            "slo_target_pct": self.slo_target_pct,
            "error_budget_remaining_pct": budget_remaining_pct,
            "p50_ms": p50,
            "p95_ms": p95,
            "p99_ms": p99,
            "services": service_rows,
            "dependency_edges": [{"source": a, "target": b} for a, b in sorted(edges)],
            "latency_series": gw_series,
            "open_incidents": sum(1 for i in self.incidents if i["status"] == "open"),
        }

    def run_rca(self, incident_id: str | None = None) -> dict[str, Any]:
        """Correlate failing traces, upstream dependency leaf nodes, and error logs for Root Cause Analysis."""
        failing = [s for s in self.spans if s["status_code"] >= 500 or s["error_log"]]
        if not failing:
            return {"root_cause_service": None, "summary": "No failing spans detected.", "evidence_logs": [], "remediation": []}

        # Leaf-most failing service (fewest failing children) is most likely origin of cascading failure
        parent_of_failures = {s["parent_service"] for s in failing if s["parent_service"]}
        failing_svcs = {s["service"] for s in failing}
        leaf_suspects = sorted(failing_svcs - parent_of_failures) or sorted(failing_svcs)
        root_svc = leaf_suspects[0]
        root_logs = sorted({s["error_log"] for s in failing if s["service"] == root_svc and s["error_log"]})

        return {
            "incident_id": incident_id or (self.incidents[0]["incident_id"] if self.incidents else "AUTO-RCA"),
            "root_cause_service": root_svc,
            "cascading_upstream_services": sorted(failing_svcs - {root_svc}),
            "failing_span_count": len(failing),
            "evidence_logs": root_logs[:5],
            "summary": (
                f"Automated RCA localized cascading 5xx errors to leaf dependency `{root_svc}` "
                f"({len(failing)} failing spans propagated upstream to {', '.join(sorted(failing_svcs - {root_svc})) or 'edge'})."
            ),
            "remediation": [
                f"Inspect connection pool saturation and latency on `{root_svc}`",
                "Enable circuit breaker / bulkhead timeout isolation on calling services",
                "Verify alert rule thresholds and error-budget burn rate",
            ],
        }

    def export_prometheus(self) -> bytes:
        return generate_latest(self.registry)
