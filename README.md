# Market Data API: Monitoring and Observability
# project 1
A small FastAPI market-data demo with Prometheus metrics, a provisioned Grafana dashboard, alert rules, Docker Compose, and a five-stage GitHub Actions pipeline.

> Quotes are deterministic demo data, not live market prices or financial advice.

## Run locally

Requirements: Docker Compose v2.

```sh
docker compose up --build
```

- API documentation: <http://localhost:8000/docs>
- Example quote: <http://localhost:8000/api/v1/quotes/AAPL>
- Liveness/readiness: <http://localhost:8000/health/live> and <http://localhost:8000/health/ready>
- Prometheus metrics: <http://localhost:8000/metrics>
- Prometheus: <http://localhost:9090>
- Grafana: <http://localhost:3000> (default local credentials: `admin` / `admin`)

Set `GRAFANA_ADMIN_PASSWORD` in the environment before starting the stack to change the local Grafana password. Do not use the development default in a deployed environment.

## Metrics and alerts

The API records request totals by method, normalized route, and status; request duration histograms; 5xx application errors; and service uptime. Grafana calculates p95 latency from histogram buckets. The provisioned Prometheus rules alert when the API is unreachable for one minute or its 5xx rate exceeds 5% for five minutes.

## Tests and checks

```sh
python -m venv .venv
# Activate the virtual environment, then:
pip install -r requirements-dev.txt
ruff check app tests
pytest
pip-audit -r requirements.txt
bandit -q -r app
```

GitHub Actions runs five dependent stages: lint, tests, dependency/static security scans, image build, and (on pushes only) GHCR publishing. Publishing requires Actions to be enabled and the repository's `GITHUB_TOKEN` to have package write permission.

## Deployment and rollback

The Compose stack includes container health checks. On a host with Docker Compose and access to the published image, configure `IMAGE_NAME` (for example `ghcr.io/owner/market-data-api-observability`) and use:

```sh
IMAGE_NAME=ghcr.io/owner/market-data-api-observability ./scripts/deploy.sh deploy <image-tag>
IMAGE_NAME=ghcr.io/owner/market-data-api-observability ./scripts/deploy.sh rollback
```

The deployment script waits for the API health check, remembers the previous successful tag in the ignored `.deploy-state` file, and restores the previous image if the new deployment fails health checks. Keep this state file between deployments to retain rollback history.
