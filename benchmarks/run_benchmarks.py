"""Benchmark for API Sentinel span ingestion and RCA correlation latency."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from api_sentinel.sentinel import SentinelEngine, SpanInput


def main() -> None:
    eng = SentinelEngine()
    t0 = time.perf_counter()
    for i in range(500):
        eng.record_span(SpanInput(service="api-gateway", endpoint="/v1/check", status_code=200, duration_ms=18.0 + (i % 5)))
    ingest_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    t1 = time.perf_counter()
    eng.run_rca()
    rca_ms = round((time.perf_counter() - t1) * 1000.0, 3)

    print(json.dumps({"ingested_500_spans_ms": ingest_ms, "rca_ms": rca_ms, "total_spans": len(eng.spans)}, indent=2))


if __name__ == "__main__":
    main()
