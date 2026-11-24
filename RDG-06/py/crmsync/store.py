"""SQLite persistence for synced customers and the sync watermark."""

from __future__ import annotations

import sqlite3
import threading
import time
from typing import Any, Iterable

SCHEMA = """
CREATE TABLE IF NOT EXISTS customers (
    crm_id     TEXT PRIMARY KEY,
    email      TEXT NOT NULL,
    name       TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    synced_at  REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS sync_state (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""

WATERMARK_KEY = "customers.updated_since"


class CustomerStore:
    """Stores customers keyed by their CRM id.

    Writes are upserts on ``crm_id``, so syncing the same record twice (for example
    when the CRM returns overlapping pages) can never create a duplicate row.
    """

    def __init__(self, path: str = ":memory:") -> None:
        # The scheduler runs syncs on its own thread, so allow the connection to be
        # shared and serialise access with a lock.
        self._db = sqlite3.connect(path, check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        self._lock = threading.Lock()
        with self._lock, self._db:
            self._db.executescript(SCHEMA)

    def upsert_many(self, customers: Iterable[dict[str, Any]]) -> int:
        rows = [
            (c["id"], c.get("email", ""), c.get("name", ""), c["updated_at"], time.time())
            for c in customers
        ]
        if not rows:
            return 0
        with self._lock, self._db:
            self._db.executemany(
                """
                INSERT INTO customers (crm_id, email, name, updated_at, synced_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT (crm_id) DO UPDATE SET
                    email = excluded.email,
                    name = excluded.name,
                    updated_at = excluded.updated_at,
                    synced_at = excluded.synced_at
                """,
                rows,
            )
        return len(rows)

    def get(self, crm_id: str) -> dict[str, Any] | None:
        with self._lock:
            row = self._db.execute("SELECT * FROM customers WHERE crm_id = ?", (crm_id,)).fetchone()
        return dict(row) if row else None

    def count(self) -> int:
        with self._lock:
            return self._db.execute("SELECT COUNT(*) FROM customers").fetchone()[0]

    def get_watermark(self) -> str | None:
        with self._lock:
            row = self._db.execute("SELECT value FROM sync_state WHERE key = ?", (WATERMARK_KEY,)).fetchone()
        return row[0] if row else None

    def set_watermark(self, value: str) -> None:
        with self._lock, self._db:
            self._db.execute(
                "INSERT INTO sync_state (key, value) VALUES (?, ?) "
                "ON CONFLICT (key) DO UPDATE SET value = excluded.value",
                (WATERMARK_KEY, value),
            )
