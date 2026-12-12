"""Send normal requests and a few errors to Family Hub.

Usage:
    python scripts/generate_traffic.py [--url http://localhost:8000] [--requests 200]
"""

import argparse
import json
import random
import time
import urllib.error
import urllib.request
from collections import Counter

MEMBERS = ["ali", "sara", "omar", "mona"]
CATEGORIES = ["food", "bills", "transport", "education", "health", "other"]


def call(base, method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(base + path, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status
    except urllib.error.HTTPError as e:
        return e.code
    except urllib.error.URLError:
        return "no response"


def spent_this_month(base):
    try:
        with urllib.request.urlopen(base + "/summary", timeout=5) as resp:
            return json.load(resp)["spent"]
    except (urllib.error.URLError, KeyError, ValueError):
        return 0


def normal_request(base):
    choice = random.random()
    if choice < 0.5:
        expense = {
            "member": random.choice(MEMBERS),
            "amount": round(random.uniform(5, 60), 2),
            "category": random.choice(CATEGORIES),
        }
        return "POST /expenses", call(base, "POST", "/expenses", expense)
    if choice < 0.8:
        return "GET /summary", call(base, "GET", "/summary")
    return "GET /health", call(base, "GET", "/health")


def error_request(base):
    choice = random.choice(["negative", "category", "too_big", "not_found"])
    member = random.choice(MEMBERS)
    if choice == "negative":
        body = {"member": member, "amount": -10, "category": "food"}
        return "POST /expenses (negative amount)", call(base, "POST", "/expenses", body)
    if choice == "category":
        body = {"member": member, "amount": 10, "category": "cars"}
        return "POST /expenses (unknown category)", call(base, "POST", "/expenses", body)
    if choice == "too_big":
        body = {"member": member, "amount": 1_000_000, "category": "bills"}
        return "POST /expenses (over budget)", call(base, "POST", "/expenses", body)
    return "GET /unknown-page", call(base, "GET", "/unknown-page")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--url", default="http://localhost:8000")
    parser.add_argument("--requests", type=int, default=200)
    parser.add_argument("--budget", type=float, default=3000, help="money available for this run")
    parser.add_argument("--error-rate", type=float, default=0.15)
    parser.add_argument("--delay", type=float, default=0.3, help="seconds between requests")
    args = parser.parse_args()

    base = args.url.rstrip("/")
    budget = round(spent_this_month(base) + args.budget, 2)
    print(f"Setting the monthly budget to {budget}: {call(base, 'PUT', '/budget', {'amount': budget})}")

    results = Counter()
    for _ in range(args.requests):
        if random.random() < args.error_rate:
            name, status = error_request(base)
        else:
            name, status = normal_request(base)
        results[(name, status)] += 1
        time.sleep(args.delay)

    print(f"\nSent {args.requests} requests to {base}\n")
    for (name, status), count in sorted(results.items(), key=lambda r: (str(r[0][1]), r[0][0])):
        print(f"  {status}  {name}: {count}")


if __name__ == "__main__":
    main()
