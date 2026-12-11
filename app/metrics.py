from prometheus_client import Counter, Gauge, Histogram, disable_created_metrics

disable_created_metrics()

REQUESTS = Counter(
    "http_requests_total",
    "HTTP requests handled by the API",
    ["method", "path", "status"],
)

LATENCY = Histogram(
    "http_request_duration_seconds",
    "Time spent handling a request",
    ["method", "path"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5),
)

EXPENSES = Counter(
    "family_hub_expenses_total",
    "Expenses recorded",
    ["category"],
)

EXPENSE_AMOUNT = Counter(
    "family_hub_expense_amount_total",
    "Total money recorded as expenses",
    ["category"],
)

REJECTED = Counter(
    "family_hub_expenses_rejected_total",
    "Expenses rejected by the API",
    ["reason"],
)

BUDGET_USED = Gauge(
    "family_hub_budget_used_ratio",
    "Share of the current month's budget already spent (0 to 1)",
)

APP_INFO = Gauge(
    "family_hub_app_info",
    "Information about the running application",
    ["owner"],
)
