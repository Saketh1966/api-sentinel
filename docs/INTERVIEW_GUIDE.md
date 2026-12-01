# Interview Preparation Guide — API Sentinel
- **Anomaly Detection**: Rolling window Z-score (`z >= 2.8`) and HTTP 5xx error checks automatically open deduplicated incidents per service.
- **Automated RCA**: Identifies leaf failing services (`failing_services - parent_of_failures`) to localize cascading upstream outages (`payments-db` -> `orders-service` -> `api-gateway`).
- **Truthful Resume Bullets**: Built **API Sentinel** (FastAPI, Prometheus, React, TypeScript) providing P50/P95/P99 latency tracking, SLA error-budget monitoring, rolling Z-score anomaly detection, and automated cascading-failure RCA.
