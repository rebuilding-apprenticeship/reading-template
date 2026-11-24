"""The database: SQLite, one connection per thread, explicit transactions."""

from __future__ import annotations

import sqlite3
import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path

SCHEMA = Path(__file__).with_name("schema.sql")


class Database:
    def __init__(self, path: str, log) -> None:
        self._path = path
        self._log = log
        self._local = threading.local()

    def _conn(self) -> sqlite3.Connection:
        conn = getattr(self._local, "conn", None)
        if conn is None:
            # isolation_level=None: autocommit, unless we say BEGIN ourselves (transaction() does).
            conn = sqlite3.connect(self._path, isolation_level=None, timeout=5.0)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA foreign_keys = ON")
            self._local.conn = conn
            self._local.depth = 0
            self._local.after_commit = []
        return conn

    def execute(self, sql: str, params: tuple = ()) -> sqlite3.Cursor:
        self._log.sql(sql, params)
        return self._conn().execute(sql, params)

    def one(self, sql: str, params: tuple = ()) -> sqlite3.Row | None:
        return self.execute(sql, params).fetchone()

    def all(self, sql: str, params: tuple = ()) -> list[sqlite3.Row]:
        return self.execute(sql, params).fetchall()

    def insert(self, sql: str, params: tuple = ()) -> int:
        return self.execute(sql, params).lastrowid

    @contextmanager
    def transaction(self) -> Iterator[None]:
        """BEGIN … COMMIT on this thread's connection. Nested calls join the outer transaction."""
        self._conn()
        local = self._local
        if local.depth:
            local.depth += 1
            try:
                yield
            finally:
                local.depth -= 1
            return
        self.execute("BEGIN IMMEDIATE")
        local.depth, local.after_commit = 1, []
        try:
            yield
        except BaseException:
            local.depth, local.after_commit = 0, []
            self.execute("ROLLBACK")
            raise
        local.depth = 0
        self.execute("COMMIT")
        callbacks, local.after_commit = local.after_commit, []
        for fn in callbacks:
            fn()

    def after_commit(self, fn: Callable[[], None]) -> None:
        """Run fn when the current transaction commits (at once, if there isn't one)."""
        self._conn()
        if self._local.depth:
            self._local.after_commit.append(fn)
        else:
            fn()

    def migrate(self) -> None:
        self._conn().executescript(SCHEMA.read_text(encoding="utf-8"))
