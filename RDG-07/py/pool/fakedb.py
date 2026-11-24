"""An in-memory stand-in for the database driver, so the pool can run on a laptop.

Each operation can be given a latency (a function returning seconds, called once per operation) and
can be made to fail. Nothing here is shared between connections except the counters on FakeDatabase,
which are protected by its own lock.
"""

from __future__ import annotations

import itertools
import threading
import time
from typing import Callable

Latency = Callable[[], float]


def _none() -> float:
    return 0.0


class DbError(Exception):
    """Anything the driver can raise: a dropped socket, a failed handshake, a server-side error."""


class FakeDatabase:
    def __init__(self) -> None:
        self.connect_latency: Latency = _none
        self.ping_latency: Latency = _none
        self.reset_latency: Latency = _none
        self.fail_connect = False
        self._lock = threading.Lock()
        self._ids = itertools.count(1)
        self.opened = 0
        self.closed = 0

    @property
    def open_connections(self) -> int:
        with self._lock:
            return self.opened - self.closed

    def connect(self) -> FakeConnection:
        _pause(self.connect_latency)
        if self.fail_connect:
            raise DbError("connection refused")
        with self._lock:
            self.opened += 1
            return FakeConnection(self, next(self._ids))

    def _closed_one(self) -> None:
        with self._lock:
            self.closed += 1


class FakeConnection:
    def __init__(self, db: FakeDatabase, conn_id: int) -> None:
        self._db = db
        self.id = conn_id
        self.broken = False
        self.is_closed = False
        self.in_transaction = False
        self.statements: list[str] = []

    def execute(self, sql: str) -> None:
        self._check()
        verb = sql.strip().split()[0].upper() if sql.strip() else ""
        if verb == "BEGIN":
            self.in_transaction = True
        elif verb in ("COMMIT", "ROLLBACK"):
            self.in_transaction = False
        self.statements.append(sql)

    def ping(self) -> bool:
        _pause(self._db.ping_latency)
        return not (self.broken or self.is_closed)

    def reset(self) -> None:
        """Roll back whatever the last user left open and clear session settings."""
        _pause(self._db.reset_latency)
        self._check()
        if self.in_transaction:
            self.statements.append("ROLLBACK")
            self.in_transaction = False

    def close(self) -> None:
        if not self.is_closed:
            self.is_closed = True
            self._db._closed_one()

    def _check(self) -> None:
        if self.is_closed:
            raise DbError(f"connection {self.id} is closed")
        if self.broken:
            raise DbError(f"connection {self.id}: server closed the connection unexpectedly")

    def __repr__(self) -> str:
        return f"<FakeConnection {self.id}>"


def _pause(latency: Latency) -> None:
    seconds = latency()
    if seconds > 0:
        time.sleep(seconds)
