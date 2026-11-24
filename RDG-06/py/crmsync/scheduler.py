"""Runs the customer sync every few minutes on a background thread."""

from __future__ import annotations

import logging
import threading
from typing import Callable

log = logging.getLogger("crmsync.scheduler")

DEFAULT_INTERVAL = 300.0  # 5 minutes, as required by the ticket


class SyncScheduler:
    """Calls `job` every `interval` seconds until stopped.

    A failing run is logged and does not stop the schedule; the next run starts
    `interval` seconds after the previous one finished, so runs never overlap.
    """

    def __init__(self, job: Callable[[], object], interval: float = DEFAULT_INTERVAL,
                 run_immediately: bool = True) -> None:
        self._job = job
        self._interval = interval
        self._run_immediately = run_immediately
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self.runs = 0
        self.failures = 0

    def start(self) -> None:
        if self._thread is not None:
            raise RuntimeError("scheduler already started")
        self._thread = threading.Thread(target=self._loop, name="crm-sync", daemon=True)
        self._thread.start()

    def stop(self, timeout: float | None = None) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout)

    def _loop(self) -> None:
        delay = 0.0 if self._run_immediately else self._interval
        while not self._stop.wait(delay):
            self._run_once()
            delay = self._interval

    def _run_once(self) -> None:
        self.runs += 1
        try:
            self._job()
        except Exception:  # keep the schedule alive; the next run will retry
            self.failures += 1
            log.exception("Customer sync failed; will retry in %.0fs", self._interval)
