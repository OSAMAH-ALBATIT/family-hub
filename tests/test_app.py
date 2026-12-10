import os
import tempfile

import pytest

os.environ["DB_PATH"] = os.path.join(tempfile.mkdtemp(), "test.db")

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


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
