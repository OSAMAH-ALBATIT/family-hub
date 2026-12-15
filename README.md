# Family Hub

[![CI/CD](https://github.com/OSAMAH-ALBATIT/family-hub/actions/workflows/ci-cd.yml/badge.svg)](https://github.com/OSAMAH-ALBATIT/family-hub/actions/workflows/ci-cd.yml)

ESOF401 Software Deployment and Maintenance - Final Assignment
Osamah Albatit - 20232022077

Family Hub is a small family budget API. The head of the family sets a monthly
budget, each family member records expenses, and the API reports how much was
spent and how much is left.

The application is packaged with Docker, built, tested and packaged automatically
by a CI/CD pipeline, and made observable with monitoring and logging tools:

| Phase | Tool | Configuration in this repository |
|---|---|---|
| Packaging | Docker and Docker Compose | `Dockerfile`, `docker-compose.yml` |
| Deployment (CI/CD) | GitHub Actions, image pushed to GitHub Container Registry | `.github/workflows/ci-cd.yml` |
| Monitoring | Prometheus and Grafana | `monitoring/prometheus/`, `monitoring/grafana/` |
| Logging (4th tool) | Grafana Loki, with Grafana Alloy as the log collector | `monitoring/loki/`, `monitoring/alloy/` |

## Architecture

![Family Hub architecture](docs/architecture.png)

- **Code:** a push to `main` starts the GitHub Actions pipeline (build, test, package),
  which pushes the image to GitHub Container Registry. `docker compose up` pulls that image.
- **Metrics:** Prometheus pulls `/metrics` from the application every 15 seconds and
  checks the alert rules. Grafana reads Prometheus with PromQL.
- **Logs:** the application writes JSON logs to stdout. Grafana Alloy reads them through
  the Docker socket, adds the `level` label and pushes them to Loki. Grafana reads Loki with LogQL.

## Quick start

Requirements: Docker with Docker Compose (Docker Desktop on Windows and macOS),
Git, Python 3 for the traffic script, and about 8 GB of RAM. GitHub Codespaces also works.

**1. Start everything**

```bash
git clone https://github.com/OSAMAH-ALBATIT/family-hub.git
cd family-hub
docker compose up -d
```

This pulls the application image that the pipeline pushed to GitHub Container
Registry and starts it together with Prometheus, Grafana, Loki and Alloy.
Check that all five containers are running (`family-hub` shows `healthy`):

```bash
docker compose ps
```

| Service | URL |
|---|---|
| Family Hub web page | http://localhost:8000 |
| Family Hub API | http://localhost:8000/health (interactive API docs at `/docs`) |
| Grafana | http://localhost:3000 (opens the Family Hub dashboard, no login needed) |
| Prometheus | http://localhost:9090 (targets at `/targets`, alerts at `/alerts`) |
| Loki | http://localhost:3100 (used by Grafana) |
| Grafana Alloy | http://localhost:12345 (collector status page) |

**2. Generate traffic** (normal requests and a few errors)

```bash
python scripts/generate_traffic.py
```

Use `python3` instead of `python` on Linux and macOS if needed.

**3. See the results**

- **Pipeline:** the [Actions tab](https://github.com/OSAMAH-ALBATIT/family-hub/actions/workflows/ci-cd.yml)
  shows the Build, Test and Package stages. A new run starts on every push, or
  with **Run workflow** on that page.
- **Metrics:** open Grafana at http://localhost:3000. The
  **Family Hub - Osamah Albatit (20232022077)** dashboard shows request count,
  error rate, response time and budget panels.
- **Logs:** at the bottom of the same dashboard, the **Logs (Loki)** section.
  Choose `ERROR` in the **Log level** box to filter by level, and type a word
  (for example `budget`) in the **Search** box.
- **Alerts:** http://localhost:9090/alerts (Prometheus) and **Alerting > Alert rules**
  in Grafana.

**4. Stop everything**

```bash
docker compose down        # add -v to also delete the stored data
```

## The application

| Method | Path | Description |
|---|---|---|
| GET | `/health` | Application and database status, with the owner's name and student ID |
| PUT | `/budget` | Set the monthly budget (`amount`, optional `month` as `YYYY-MM`) |
| POST | `/expenses` | Record an expense for the current month (`member`, `amount`, `category`) |
| GET | `/summary` | Spent and remaining budget, by member and by category (optional `?month=`) |

Allowed categories: `food`, `bills`, `transport`, `education`, `health`, `other`.
`GET /metrics` is the monitoring endpoint read by Prometheus.

### Web page

`http://localhost:8000` opens a small web page (`app/static/`: HTML, CSS and JavaScript).
It is not a separate API: it only calls the four endpoints above. It shows the remaining
budget, a warning at 80%, spending by member and by category, and the last six months
(`/summary?month=`), and has forms to add an expense (`POST /expenses`) and set the
budget (`PUT /budget`). It also works on a phone.

Example:

```bash
curl -X PUT localhost:8000/budget -H "Content-Type: application/json" -d '{"amount": 1000}'
curl -X POST localhost:8000/expenses -H "Content-Type: application/json" -d '{"member": "ali", "amount": 120, "category": "food"}'
curl localhost:8000/summary
```

### Logs

Every log line is a JSON object written to stdout, with `time`, `level`,
`logger`, `owner` (name and student ID) and `message`:

- `INFO`: every request (method, path, status, duration), budget set, expense added
- `WARNING`: 80% of the monthly budget is used, or no budget is set
- `ERROR`: negative amount, unknown category, budget exceeded, database unavailable

### Configuration

| Variable | Default | Description |
|---|---|---|
| `APP_OWNER` | `student` (`OSAMAH ALBATIT - 20232022077` in Compose) | Shown in `/health`, in every log line and in the metrics |
| `DB_PATH` | `family_hub.db` (`/data/family_hub.db` in the image) | SQLite database file |

### Tests

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
python -m pytest -v
```

## CI/CD pipeline

`.github/workflows/ci-cd.yml` runs on every push and pull request to `main`, and
on demand. It has three stages, each one starting only if the previous one passed:

1. **Build**: install the dependencies, check them with `pip check` and compile the code.
2. **Test**: run the automated tests with pytest.
3. **Package**: build the Docker image, start it and check `/health`, then push it
   to GitHub Container Registry as `ghcr.io/osamah-albatit/family-hub` (pushes
   from `main` only).

Image tags: `latest` (last build of `main`) and `sha-<commit>` (one per commit).
The registry login uses the built-in `GITHUB_TOKEN`, so no password is stored in
the repository.

To deploy the newest image after the pipeline runs again:

```bash
docker compose pull app
docker compose up -d
```

To build the image from the local source code instead: `docker compose up -d --build`.

## Monitoring

The application exposes these metrics at `/metrics`:

| Metric | Type | Description |
|---|---|---|
| `http_requests_total` | counter | Requests by `method`, `path` and `status` (`path` is the route, `/static` for the page files, `unmatched` for unknown paths) |
| `http_request_duration_seconds` | histogram | Response time by `method` and `path` |
| `family_hub_expenses_total` | counter | Expenses recorded, by `category` |
| `family_hub_expense_amount_total` | counter | Money recorded, by `category` |
| `family_hub_expenses_rejected_total` | counter | Rejected expenses, by `reason` |
| `family_hub_budget_used_ratio` | gauge | Share of this month's budget already spent |
| `family_hub_app_info` | gauge | Application owner (name and student ID) |

**Prometheus** scrapes the app every 15 seconds (`monitoring/prometheus/prometheus.yml`)
and evaluates three alert rules (`monitoring/prometheus/alerts.yml`):

- `FamilyHubDown`: the API cannot be scraped for 1 minute
- `HighErrorRate`: more than 20% of requests fail over 5 minutes
- `BudgetAlmostUsed`: 80% or more of the monthly budget is spent

**Grafana** is configured from files in the repository, so nothing is set up by hand:

- `monitoring/grafana/provisioning/datasources/datasources.yml`: Prometheus and Loki data sources
- `monitoring/grafana/provisioning/dashboards/dashboards.yml`: loads the dashboard file
- `monitoring/grafana/dashboards/family-hub.json`: the **Family Hub - Osamah Albatit (20232022077)** dashboard
- `monitoring/grafana/provisioning/alerting/alerts.yml`: Grafana alert rules (high error rate, API down)

The dashboard has 14 panels. Metrics: API status, requests per second, error rate,
p95 response time, budget used, request count by status code, response time by
endpoint (p50/p95), requests by endpoint, rejected expenses by reason, money spent
by category and expenses recorded by category. Logs: log lines by level, error
logs and log search.

The dashboard opens without logging in (read-only viewer). To change settings,
sign in as `admin`. No password is stored in the repository: set
`GF_SECURITY_ADMIN_PASSWORD` in your shell before the first start, otherwise
Grafana uses its default `admin` password and asks you to change it at the first login.

## Logging

Grafana Alloy reads the application container's output through the Docker socket,
takes the `level` field of each JSON line as a label and sends the logs to Loki.
Grafana shows them next to the metrics.

- `monitoring/alloy/config.alloy`: finds the `app` container, parses the JSON and pushes to Loki
- `monitoring/loki/loki.yml`: single-node Loki that keeps the logs on disk for 7 days

Besides the dashboard, the same searches work in Grafana **Explore** with the Loki data source:

```logql
{job="family-hub", level="ERROR"}                          # filter by log level
{job="family-hub"} |= "budget exceeded"                    # search for text
sum by (level) (count_over_time({job="family-hub"}[5m]))   # log lines per level
```

## Traffic script

`scripts/generate_traffic.py` uses only the Python standard library. It raises the
monthly budget for the run, then sends normal requests and a few errors (negative
amount, unknown category, over budget, unknown page) and prints a summary.

```bash
python scripts/generate_traffic.py                                    # 200 requests, about 15% errors
python scripts/generate_traffic.py --requests 500 --error-rate 0.3    # more traffic, more errors
python scripts/generate_traffic.py --help                             # all options
```

## Run the application without Compose

Stop Compose first (`docker compose down`), because both use port 8000.

```bash
docker run -d --name family-hub-only -p 8000:8000 \
  -e APP_OWNER="OSAMAH ALBATIT - 20232022077" \
  -v family-hub-data:/data \
  ghcr.io/osamah-albatit/family-hub:latest
```

Or without Docker, after the steps in [Tests](#tests): `uvicorn app.main:app --reload`.

## Project structure

```
app/                       application code (FastAPI): main.py, metrics.py, logger.py, db.py
app/static/                web page (HTML, CSS, JavaScript)
tests/                     automated tests (pytest)
scripts/                   traffic generation script
.github/workflows/         CI/CD pipeline (GitHub Actions)
monitoring/prometheus/     Prometheus scrape configuration and alert rules
monitoring/grafana/        Grafana data sources, dashboard and alert rules
monitoring/loki/           Loki configuration
monitoring/alloy/          Grafana Alloy log collector configuration
docs/                      architecture diagram
Dockerfile                 application image
docker-compose.yml         starts the application and all the tools
requirements.txt           runtime dependencies
requirements-dev.txt       test dependencies
```
