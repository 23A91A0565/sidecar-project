# Sidecar Pattern: Centralized Logging and Metrics with Docker Compose

This project implements three application services (`user-service`, `product-service`, `order-service`) using the sidecar pattern for centralized logging and metrics enrichment.

## Architecture

Each application service has:
- A **logging sidecar** that tails `/var/log/app/app.log`, enriches each log line with `service_name` and `environment`, and forwards to the log aggregator.
- A **metrics sidecar** that scrapes the app's `/metrics`, enriches each metric sample with labels (`service_name`, `environment`), and re-exposes `/metrics` on its own port.

A `log-aggregator` service receives logs at `POST /logs`, stores the latest 10 in memory, and serves them from `GET /logs`.

## Project Structure

- `user-service/`
- `product-service/`
- `order-service/`
- `logging-sidecar/`
- `metrics-sidecar/`
- `log-aggregator/`
- `docker-compose.yml`
- `.env.example`

## Run

1. Copy env template:
   - `cp .env.example .env` (Linux/macOS)
   - `Copy-Item .env.example .env` (PowerShell)
2. Start the stack:
   - `docker compose up -d --build`
3. Check status:
   - `docker compose ps`

## Quick Verification

### 1) Health checks
- `http://localhost:3001/health`
- `http://localhost:3002/health`
- `http://localhost:3003/health`
- `http://localhost:9101/health`
- `http://localhost:9102/health`
- `http://localhost:9103/health`
- `http://localhost:8080/health`

### 2) App metrics (raw)
- `curl http://localhost:3001/metrics`
- `curl http://localhost:3002/metrics`
- `curl http://localhost:3003/metrics`

### 3) Sidecar metrics (enriched)
- `curl http://localhost:9101/metrics`
- `curl http://localhost:9102/metrics`
- `curl http://localhost:9103/metrics`

Expected metric sample format:

`http_requests_total{method="GET",path="/health",service_name="user-service",environment="development"} 1`

### 4) Logging pipeline
1. Trigger traffic:
   - `curl http://localhost:3001/health`
   - `curl http://localhost:3002/health`
   - `curl http://localhost:3003/health`
2. Check aggregator output:
   - `curl http://localhost:8080/logs`

Expected result: array entries with fields:
- `level`
- `message`
- `timestamp`
- `service_name`
- `environment`

## Requirement Mapping

- JSON application logs to `/var/log/app/app.log`: implemented in each app service.
- Shared named log volume per app + logging sidecar: configured in `docker-compose.yml`.
- Log aggregator with `POST /logs` (202) and `GET /logs` (last 10): implemented.
- Metrics endpoint in each app (`text/plain`, Prometheus format): implemented.
- Metrics sidecar scraping + enriched `/metrics`: implemented.
- Labels added by metrics sidecar (`service_name`, `environment`): implemented for every metric sample line.
- Service/sidecar health checks and startup dependencies: implemented in Compose.
- `.env.example` documents required environment variables: included.

## Stop and Cleanup

- Stop services: `docker compose down`
- Stop and remove volumes: `docker compose down -v`
