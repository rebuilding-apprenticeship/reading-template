"""Logging. Plain lines on stderr; trace and SQL lines only when switched on in the settings."""

from __future__ import annotations

import sys
import threading
import traceback
from typing import TextIO


class Log:
    def __init__(self, trace: bool = False, sql: bool = False, out: TextIO | None = None) -> None:
        self.tracing = trace
        self.sql_enabled = sql
        self._out = out or sys.stderr
        self._lock = threading.Lock()

    def _write(self, line: str) -> None:
        with self._lock:
            print(line, file=self._out, flush=True)

    def info(self, msg: str, **fields: object) -> None:
        self._write(" ".join([f"info  {msg}", *(f"{k}={v}" for k, v in fields.items())]))

    def exception(self, msg: str, **fields: object) -> None:
        self._write(" ".join([f"error {msg}", *(f"{k}={v}" for k, v in fields.items())]))
        self._write(traceback.format_exc().rstrip())

    def trace(self, component: str, msg: str) -> None:
        if self.tracing:
            self._write(f"[{threading.current_thread().name:>9}] {component:<10} {msg}")

    def sql(self, statement: str, params: tuple) -> None:
        if self.sql_enabled:
            compact = " ".join(statement.split())
            self._write(f"[{threading.current_thread().name:>9}] sql        {compact}  {list(params)}")
