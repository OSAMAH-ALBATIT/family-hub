import os
import sqlite3
from contextlib import contextmanager

DB_PATH = os.getenv("DB_PATH", "family_hub.db")


@contextmanager
def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def init_db():
    with get_conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS budget (
                month TEXT PRIMARY KEY,
                amount REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS expenses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                member TEXT NOT NULL,
                amount REAL NOT NULL,
                category TEXT NOT NULL,
                month TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            """
        )
