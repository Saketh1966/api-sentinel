"""FastAPI application for API Sentinel."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from api_sentinel import __version__
from api_sentinel.sentinel import AlertRuleInput, IncidentUpdateInput, SentinelEngine, SpanInput


def create_app() -> FastAPI:
    engine = SentinelEngine()
    app = FastAPI(title="API Sentinel", version=__version__)
    app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=False, allow_methods=["*"], allow_headers=["*"])

    @app.get("/api/v1/health")
    async def health() -> dict[str, Any]:
        return {"status": "ok", "version": __version__, "spans": len(engine.spans)}

    @app.get("/api/v1/dashboard")
    async def dashboard() -> dict[str, Any]:
        return engine.dashboard_summary()

    @app.post("/api/v1/spans")
    async def ingest_span(body: SpanInput) -> dict[str, Any]:
        return {"span": engine.record_span(body)}

    @app.get("/api/v1/traces")
    async def traces(limit: int = 30) -> dict[str, Any]:
        return {"traces": list(reversed(engine.spans[-limit:]))}

    @app.get("/api/v1/incidents")
    async def incidents() -> dict[str, Any]:
        return {"incidents": engine.incidents, "alert_rules": engine.alert_rules}

    @app.patch("/api/v1/incidents/{incident_id}")
    async def update_incident(incident_id: str, body: IncidentUpdateInput) -> dict[str, Any]:
        inc = next((i for i in engine.incidents if i["incident_id"] == incident_id), None)
        if not inc:
            raise HTTPException(status_code=404, detail="Incident not found")
        inc["status"] = body.status
        inc["notes"] = body.notes
        return {"incident": inc}

    @app.post("/api/v1/alert-rules")
    async def add_rule(body: AlertRuleInput) -> dict[str, Any]:
        rule = {"id": f"rule-{len(engine.alert_rules) + 1}", **body.model_dump()}
        engine.alert_rules.append(rule)
        return {"rule": rule}

    @app.get("/api/v1/rca")
    async def rca(incident_id: str | None = None) -> dict[str, Any]:
        return engine.run_rca(incident_id)

    @app.get("/metrics")
    async def metrics() -> Response:
        return Response(content=engine.export_prometheus(), media_type="text/plain; version=0.0.4")

    dist_dir = Path(__file__).resolve().parent.parent / "frontend" / "dist"
    if dist_dir.exists() and (dist_dir / "index.html").exists():
        assets_dir = dist_dir / "assets"
        if assets_dir.exists():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="frontend-assets")

        @app.get("/{full_path:path}")
        async def serve_spa(full_path: str):
            if full_path.startswith("api/") or full_path == "metrics":
                raise HTTPException(status_code=404, detail="Not found")
            candidate = dist_dir / full_path
            if full_path and candidate.exists() and candidate.is_file():
                return FileResponse(str(candidate))
            return FileResponse(str(dist_dir / "index.html"))

    return app


app = create_app()
