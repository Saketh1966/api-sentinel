"""Tests for API Sentinel anomaly detection, SLA tracking, Prometheus /metrics, incidents, and RCA."""

from fastapi.testclient import TestClient

from api_sentinel.main import create_app


def test_sentinel_observability_rca_and_prometheus() -> None:
    with TestClient(create_app()) as client:
        assert client.get("/api/v1/health").status_code == 200
        dash = client.get("/api/v1/dashboard").json()
        assert dash["total_spans"] >= 180
        assert dash["open_incidents"] >= 1

        rca = client.get("/api/v1/rca").json()
        assert rca["root_cause_service"] == "payments-db"
        assert len(rca["evidence_logs"]) >= 1

        # Ingest new healthy span and verify Prometheus export
        sp = client.post(
            "/api/v1/spans",
            json={"service": "auth-service", "endpoint": "/verify", "status_code": 200, "duration_ms": 12.5},
        )
        assert sp.status_code == 200
        prom = client.get("/metrics")
        assert prom.status_code == 200
        assert "sentinel_spans_total" in prom.text
