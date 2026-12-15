import os
import time
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from pydantic import BaseModel, Field

from app.db import get_conn, init_db
from app.logger import get_logger
from app.metrics import APP_INFO, BUDGET_USED, EXPENSE_AMOUNT, EXPENSES, LATENCY, REJECTED, REQUESTS

log = get_logger()

OWNER = os.getenv("APP_OWNER", "student")
CATEGORIES = {"food", "bills", "transport", "education", "health", "other"}
WARNING_LEVEL = 0.8
STATIC_DIR = Path(__file__).parent / "static"


def current_month():
    return datetime.now(timezone.utc).strftime("%Y-%m")


def budget_used_ratio():
    with get_conn() as conn:
        budget, spent = month_totals(conn, current_month())
    return spent / budget if budget else 0.0


@asynccontextmanager
async def lifespan(app):
    init_db()
    APP_INFO.labels(owner=OWNER).set(1)
    BUDGET_USED.set_function(budget_used_ratio)
    log.info("Family Hub started", extra={"extra_data": {"owner": OWNER}})
    yield
    log.info("Family Hub stopped")


app = FastAPI(title=f"Family Hub - {OWNER}", lifespan=lifespan)


class BudgetIn(BaseModel):
    amount: float = Field(gt=0)
    month: str | None = None


class ExpenseIn(BaseModel):
    member: str = Field(min_length=1)
    amount: float
    category: str


@app.middleware("http")
async def observe_requests(request: Request, call_next):
    if request.url.path == "/metrics":
        return await call_next(request)

    start = time.perf_counter()
    status = 500
    try:
        response = await call_next(request)
        status = response.status_code
        return response
    finally:
        seconds = time.perf_counter() - start
        route = request.scope.get("route")
        if route:
            path = route.path
        elif request.url.path.startswith("/static/"):
            path = "/static"
        else:
            path = "unmatched"
        REQUESTS.labels(request.method, path, str(status)).inc()
        LATENCY.labels(request.method, path).observe(seconds)
        log.info(
            "request",
            extra={"extra_data": {
                "method": request.method,
                "path": request.url.path,
                "status": status,
                "duration_ms": round(seconds * 1000, 2),
            }},
        )


@app.get("/metrics", include_in_schema=False)
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


# The web page is a static file. It only calls the API endpoints below.
@app.get("/", include_in_schema=False)
def web_page():
    return FileResponse(STATIC_DIR / "index.html")


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/health")
def health():
    try:
        with get_conn() as conn:
            conn.execute("SELECT 1")
        return {"status": "ok", "owner": OWNER}
    except Exception as e:
        log.error("database check failed", extra={"extra_data": {"error": str(e)}})
        raise HTTPException(status_code=503, detail="database unavailable")


@app.put("/budget")
def set_budget(body: BudgetIn):
    month = body.month or current_month()
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO budget (month, amount) VALUES (?, ?) "
            "ON CONFLICT(month) DO UPDATE SET amount = excluded.amount",
            (month, body.amount),
        )
    log.info("budget set", extra={"extra_data": {"month": month, "amount": body.amount}})
    return {"month": month, "amount": body.amount}


def month_totals(conn, month):
    row = conn.execute("SELECT amount FROM budget WHERE month = ?", (month,)).fetchone()
    budget = row["amount"] if row else None
    spent = conn.execute(
        "SELECT COALESCE(SUM(amount), 0) AS s FROM expenses WHERE month = ?", (month,)
    ).fetchone()["s"]
    return budget, spent


@app.post("/expenses", status_code=201)
def add_expense(body: ExpenseIn):
    category = body.category.lower()
    if body.amount <= 0:
        REJECTED.labels("invalid_amount").inc()
        log.error("invalid expense amount", extra={"extra_data": {"member": body.member, "amount": body.amount}})
        raise HTTPException(status_code=400, detail="amount must be positive")
    if category not in CATEGORIES:
        REJECTED.labels("unknown_category").inc()
        log.error("unknown category", extra={"extra_data": {"category": category}})
        raise HTTPException(status_code=400, detail=f"category must be one of {sorted(CATEGORIES)}")

    month = current_month()
    with get_conn() as conn:
        budget, spent = month_totals(conn, month)
        if budget is None:
            REJECTED.labels("no_budget").inc()
            log.warning("no budget set for month", extra={"extra_data": {"month": month}})
            raise HTTPException(status_code=400, detail="no budget set for this month")
        if spent + body.amount > budget:
            REJECTED.labels("budget_exceeded").inc()
            log.error(
                "budget exceeded",
                extra={"extra_data": {"member": body.member, "amount": body.amount, "remaining": round(budget - spent, 2)}},
            )
            raise HTTPException(status_code=409, detail="expense exceeds remaining budget")

        cur = conn.execute(
            "INSERT INTO expenses (member, amount, category, month, created_at) VALUES (?, ?, ?, ?, ?)",
            (body.member, body.amount, category, month, datetime.now(timezone.utc).isoformat()),
        )
        expense_id = cur.lastrowid
        spent += body.amount

    EXPENSES.labels(category).inc()
    EXPENSE_AMOUNT.labels(category).inc(body.amount)
    log.info(
        "expense added",
        extra={"extra_data": {"member": body.member, "amount": body.amount, "category": category}},
    )
    if spent >= budget * WARNING_LEVEL:
        log.warning(
            "budget almost used",
            extra={"extra_data": {"month": month, "used_percent": round(spent / budget * 100, 1)}},
        )
    return {"id": expense_id, "member": body.member, "amount": body.amount, "category": category}


@app.get("/summary")
def summary(month: str | None = None):
    month = month or current_month()
    with get_conn() as conn:
        budget, spent = month_totals(conn, month)
        by_member = conn.execute(
            "SELECT member, SUM(amount) AS total FROM expenses WHERE month = ? GROUP BY member", (month,)
        ).fetchall()
        by_category = conn.execute(
            "SELECT category, SUM(amount) AS total FROM expenses WHERE month = ? GROUP BY category", (month,)
        ).fetchall()
    return {
        "month": month,
        "budget": budget,
        "spent": spent,
        "remaining": None if budget is None else round(budget - spent, 2),
        "by_member": {r["member"]: r["total"] for r in by_member},
        "by_category": {r["category"]: r["total"] for r in by_category},
    }
