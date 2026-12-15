import os
import tempfile

import pytest

os.environ["DB_PATH"] = os.path.join(tempfile.mkdtemp(), "test.db")

from fastapi.testclient import TestClient  # noqa: E402

from app.main import OWNER, app  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"
    assert "owner" in r.json()


def test_expense_without_budget(client):
    r = client.post("/expenses", json={"member": "ali", "amount": 50, "category": "food"})
    assert r.status_code == 400


def test_budget_and_expenses(client):
    assert client.put("/budget", json={"amount": 1000}).status_code == 200

    r = client.post("/expenses", json={"member": "ali", "amount": 300, "category": "food"})
    assert r.status_code == 201

    r = client.post("/expenses", json={"member": "sara", "amount": 200, "category": "bills"})
    assert r.status_code == 201

    s = client.get("/summary").json()
    assert s["spent"] == 500
    assert s["remaining"] == 500
    assert s["by_member"] == {"ali": 300, "sara": 200}


def test_invalid_expenses(client):
    assert client.post("/expenses", json={"member": "ali", "amount": -5, "category": "food"}).status_code == 400
    assert client.post("/expenses", json={"member": "ali", "amount": 5, "category": "cars"}).status_code == 400
    assert client.post("/expenses", json={"member": "ali", "amount": 9999, "category": "food"}).status_code == 409


def test_metrics(client):
    client.get("/summary")
    client.get("/does-not-exist")

    r = client.get("/metrics")
    assert r.status_code == 200
    text = r.text

    assert 'http_requests_total{method="GET",path="/summary",status="200"}' in text
    assert 'http_requests_total{method="GET",path="unmatched",status="404"}' in text
    assert "http_request_duration_seconds_bucket" in text
    assert 'family_hub_expenses_total{category="food"} 1.0' in text
    assert 'family_hub_expenses_rejected_total{reason="budget_exceeded"} 1.0' in text
    assert "family_hub_budget_used_ratio 0.5" in text
    assert f'family_hub_app_info{{owner="{OWNER}"}} 1.0' in text
    assert 'path="/metrics"' not in text


def test_web_page(client):
    r = client.get("/")
    assert r.status_code == 200
    assert "text/html" in r.headers["content-type"]
    assert "Family Hub" in r.text

    assert client.get("/static/app.js").status_code == 200
    assert client.get("/static/styles.css").status_code == 200

    text = client.get("/metrics").text
    assert 'http_requests_total{method="GET",path="/static",status="200"}' in text
