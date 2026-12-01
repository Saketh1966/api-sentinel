<p align="center"><img src="assets/banner.svg" alt="API Sentinel Banner" width="100%" /></p>
<h1 align="center">API Sentinel</h1>
<p align="center"><strong>Intelligent API Observability &amp; Incident Analysis Platform with Z-Score Anomaly Detection, Distributed Tracing, SLA Error Budgets, Prometheus Metrics, and Automated Root Cause Analysis.</strong></p>

## Preview
<p align="center"><img src="assets/sentinel_overview.png" alt="API Sentinel Dashboard" width="100%" /></p>

## Quick Start & Tests
```bash
pip install -e ".[dev]"
cd frontend && npm install && npm run build && cd ..
uvicorn api_sentinel.main:app --host 127.0.0.1 --port 8008
pytest -v && python benchmarks/run_benchmarks.py
```

## Documentation
- [PRD](docs/PRD.md) · [Architecture](docs/ARCHITECTURE.md) · [Interview Guide](docs/INTERVIEW_GUIDE.md)
