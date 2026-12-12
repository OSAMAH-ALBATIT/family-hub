# Family Hub

[![CI/CD](https://github.com/OSAMAH-ALBATIT/family-hub/actions/workflows/ci-cd.yml/badge.svg)](https://github.com/OSAMAH-ALBATIT/family-hub/actions/workflows/ci-cd.yml)

ESOF401 Software Deployment and Maintenance - Final Assignment
Osamah Albatit - 20232022077

Family Hub is a small family budget API. The head of the family sets a monthly
budget, each family member records expenses, and the API reports how much was
spent and how much is left.

The project packages the application with Docker, builds and tests it with a
CI/CD pipeline, and makes it observable with monitoring and logging tools.

## Endpoints

| Method | Path | Description |
|---|---|---|
| GET | `/health` | Application and database status |
| PUT | `/budget` | Set the budget for the current month |
| POST | `/expenses` | Record an expense (`member`, `amount`, `category`) |
| GET | `/summary` | Spent and remaining budget, by member and by category |

Allowed categories: `food`, `bills`, `transport`, `education`, `health`, `other`.

`GET /metrics` exposes the metrics for Prometheus (see Monitoring below).

## Logs

Logs are written to stdout in JSON format:

- `INFO`: every request, budget set, expense added
- `WARNING`: 80% of the monthly budget is used, or no budget is set
- `ERROR`: negative amount, unknown category, budget exceeded

## Monitoring

The application exposes Prometheus metrics at `/metrics`:

| Metric | Type | Description |
|---|---|---|
| `http_requests_total` | counter | Requests by `method`, `path` and `status` |
| `http_request_duration_seconds` | histogram | Response time by `method` and `path` |
| `family_hub_expenses_total` | counter | Expenses recorded, by `category` |
| `family_hub_expense_amount_total` | counter | Money recorded, by `category` |
| `family_hub_expenses_rejected_total` | counter | Rejected expenses, by `reason` |
| `family_hub_budget_used_ratio` | gauge | Share of this month's budget already spent |
| `family_hub_app_info` | gauge | Application owner (name and student ID) |

Prometheus scrapes the app every 15 seconds (`monitoring/prometheus/prometheus.yml`)
and evaluates three alert rules (`monitoring/prometheus/alerts.yml`):

- `FamilyHubDown`: the API cannot be scraped for 1 minute
- `HighErrorRate`: more than 20% of requests fail over 5 minutes
- `BudgetAlmostUsed`: 80% or more of the monthly budget is spent

### Grafana

Grafana is configured from files in the repository, so nothing has to be set up by hand:

- `monitoring/grafana/provisioning/datasources/datasources.yml`: Prometheus data source
- `monitoring/grafana/provisioning/dashboards/dashboards.yml`: loads the dashboards folder
- `monitoring/grafana/dashboards/family-hub.json`: the **Family Hub - Osamah Albatit (20232022077)** dashboard
- `monitoring/grafana/provisioning/alerting/alerts.yml`: Grafana alert rules (high error rate, API down)

The dashboard has 11 panels: API status, requests per second, error rate,
p95 response time, budget used, request count by status code, response time by
endpoint (p50/p95), requests by endpoint, rejected expenses by reason, money spent
by category and expenses recorded by category.

The dashboard opens without logging in (read-only viewer). To change settings,
sign in as `admin`. No password is stored in the repository: set
`GF_SECURITY_ADMIN_PASSWORD` in your shell before the first start, otherwise
Grafana uses its default `admin` password and asks you to change it at the first login.

## Configuration

| Variable | Default | Description |
|---|---|---|
| `APP_OWNER` | `student` | Name and student ID, shown in `/health` and in every log line |
| `DB_PATH` | `family_hub.db` | SQLite database file |

## CI/CD pipeline

The GitHub Actions workflow in `.github/workflows/ci-cd.yml` runs on every push
and pull request to `main`, in three stages:

1. **Build**: install the dependencies, check them with `pip check` and compile the code.
2. **Test**: run the automated tests with pytest.
3. **Package**: build the Docker image, start it and check `/health`, then push it
   to GitHub Container Registry (pushes to `main` only).

The registry login uses the built-in `GITHUB_TOKEN`, so no password is stored in the repository.

Image tags: `latest` (last build of `main`) and `sha-<commit>` (one per commit).

## Run everything with Docker Compose

```bash
docker compose up -d
```

This pulls the image that the pipeline pushed to GitHub Container Registry and
starts it together with the monitoring tools. To deploy a newer image after the
pipeline runs again:

```bash
docker compose pull app
docker compose up -d
```

To build the image from the local source code instead, add `--build`:
`docker compose up -d --build`.

| Service | URL |
|---|---|
| Family Hub API | http://localhost:8000 (docs at `/docs`) |
| Prometheus | http://localhost:9090 (targets at `/targets`, alerts at `/alerts`) |
| Grafana | http://localhost:3000 (opens the Family Hub dashboard) |

Stop everything with `docker compose down` (add `-v` to delete the data volumes).

## Generate traffic

`scripts/generate_traffic.py` sends normal requests and a few errors (negative
amount, unknown category, over budget, unknown page) so the results appear in
the monitoring and logging tools. It uses only the Python standard library.

```bash
python scripts/generate_traffic.py                 # 200 requests, about 15% errors
python scripts/generate_traffic.py --requests 500 --error-rate 0.3
```

## Run the app container only

```bash
docker build -t family-hub .
docker run -d --name family-hub -p 8000:8000 \
  -e APP_OWNER="OSAMAH ALBATIT - 20232022077" \
  -v family-hub-data:/data \
  family-hub
curl http://localhost:8000/health
```

Or pull the image built by the pipeline:

```bash
docker run -d --name family-hub -p 8000:8000 \
  -e APP_OWNER="OSAMAH ALBATIT - 20232022077" \
  -v family-hub-data:/data \
  ghcr.io/osamah-albatit/family-hub:latest
```

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
python -m pytest -q
uvicorn app.main:app --reload
```

Interactive API docs: http://localhost:8000/docs

## Project structure

```
app/                 application code (FastAPI)
.github/workflows/   CI/CD pipeline (GitHub Actions)
tests/               automated tests (pytest)
monitoring/          Prometheus and Grafana configuration, dashboards and alert rules
scripts/             traffic generation script
Dockerfile           container image
docker-compose.yml   starts the app and the monitoring tools
requirements.txt     runtime dependencies
requirements-dev.txt test dependencies
```
