# Family Hub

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

## Logs

Logs are written to stdout in JSON format:

- `INFO`: every request, budget set, expense added
- `WARNING`: 80% of the monthly budget is used, or no budget is set
- `ERROR`: negative amount, unknown category, budget exceeded

## Configuration

| Variable | Default | Description |
|---|---|---|
| `APP_OWNER` | `student` | Name and student ID, shown in `/health` and in every log line |
| `DB_PATH` | `family_hub.db` | SQLite database file |

## Run with Docker

```bash
docker build -t family-hub .
docker run -d --name family-hub -p 8000:8000 \
  -e APP_OWNER="OSAMAH ALBATIT - 20232022077" \
  -v family-hub-data:/data \
  family-hub
curl http://localhost:8000/health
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
tests/               automated tests (pytest)
Dockerfile           container image
requirements.txt     runtime dependencies
requirements-dev.txt test dependencies
```
