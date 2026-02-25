# Submission Checklist

Use this checklist before final submission.

## Required Artifacts

- [x] `docker-compose.yml` orchestrates full stack with health checks.
- [x] Dockerfile for each containerized component:
  - [x] `user-service/Dockerfile`
  - [x] `product-service/Dockerfile`
  - [x] `order-service/Dockerfile`
  - [x] `logging-sidecar/Dockerfile`
  - [x] `metrics-sidecar/Dockerfile`
  - [x] `log-aggregator/Dockerfile`
- [x] Source code for all app services:
  - [x] `user-service/app.py`
  - [x] `product-service/app.py`
  - [x] `order-service/app.py`
- [x] Source code for sidecars:
  - [x] `logging-sidecar/sidecar.py`
  - [x] `metrics-sidecar/sidecar.py`
- [x] Source code for mock log aggregator:
  - [x] `log-aggregator/app.py`
- [x] `README.md` with setup and run instructions.
- [x] `.env.example` documenting all required env variables.

## Requirement Validation Checklist

- [x] Three app services exist and expose `GET /health`.
- [x] Each app writes JSON logs to `/var/log/app/app.log` with:
  - [x] `level`
  - [x] `message`
  - [x] `timestamp` (ISO-8601)
- [x] Named log volume exists per app and is shared with logging sidecar.
- [x] Logging sidecar mounts shared volume read-only.
- [x] Log aggregator implements:
  - [x] `POST /logs` (returns `202 Accepted`)
  - [x] `GET /logs` (returns last 10 logs)
- [x] Logging sidecar enriches each log with:
  - [x] `service_name`
  - [x] `environment`
- [x] Each app exposes `GET /metrics` with `Content-Type: text/plain` and Prometheus-format metric(s).
- [x] Metrics sidecar scrapes app metrics periodically and re-exposes `GET /metrics` on dedicated port.
- [x] Metrics sidecar adds labels to metric sample lines:
  - [x] `service_name`
  - [x] `environment`
- [x] App code remains infrastructure-agnostic (no external observability forwarding SDKs).

## Final Runtime Smoke Test

- [x] Run: `docker compose up -d --build`
- [x] Check: `docker compose ps` (all healthy)
- [x] Trigger traffic:
  - [x] `GET /health` for all three app services
- [x] Validate:
  - [x] App metrics endpoints return 200 + `text/plain`
  - [x] Sidecar metrics endpoints return enriched metrics
  - [x] Aggregator `GET /logs` returns enriched log entries

## Optional Cleanup

- [ ] `docker compose down`
- [ ] `docker compose down -v`
