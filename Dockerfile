FROM node:22-alpine AS frontend-builder
WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml README.md ./
COPY api_sentinel ./api_sentinel
COPY --from=frontend-builder /app/frontend/dist ./frontend/dist
RUN pip install --no-cache-dir .
EXPOSE 8008
CMD ["uvicorn", "api_sentinel.main:app", "--host", "0.0.0.0", "--port", "8008"]
