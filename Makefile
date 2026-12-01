.PHONY: test bench dev-backend build-frontend
test:
	pytest -v
bench:
	python benchmarks/run_benchmarks.py
dev-backend:
	uvicorn api_sentinel.main:app --reload --port 8008
build-frontend:
	cd frontend && npm run build
