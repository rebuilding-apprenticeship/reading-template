"""Wiring: build the components, start them in order, drain them on shutdown."""

from __future__ import annotations

import asyncio
from typing import Callable, Mapping, Protocol

from . import config as config_mod
from .api import Api
from .catalog import Catalog, CatalogUpstream
from .clock import Clock
from .logs import Logger
from .payments import Gateway, PaymentsClient
from .spool import Spool
from .store import Database, OrderStore
from .worker import Worker


class Metrics(Protocol):
    async def connect(self, addr: str) -> None: ...


class App:
    def __init__(
        self,
        env: Mapping[str, str],
        *,
        host: str,
        version: str,
        clock: Clock,
        sink: Callable[[str], None],
        db: Database,
        gateway: Gateway,
        catalog_upstream: CatalogUpstream,
        metrics: Metrics,
        new_id: Callable[[], str] | None = None,
    ) -> None:
        self.log = Logger(host, "main", clock, sink)
        self.config = cfg = config_mod.load(env, host, version, self.log.child("config"))
        self.clock = clock
        self._metrics = metrics
        self.spool = Spool(
            cfg.data_dir / "spool.jsonl", clock, self.log.child("spool"),
            visibility_timeout=cfg.visibility_timeout_s, block_bytes=cfg.spool_block_bytes, flush_s=cfg.spool_flush_s,
        )
        self.catalog = Catalog(catalog_upstream, clock, self.log.child("catalog"), cfg.catalog_refresh_s)
        self.store = OrderStore(db, clock, self.log.child("store"))
        extra = {"new_id": new_id} if new_id else {}
        payments = PaymentsClient(
            gateway, clock, self.log.child("payments"), timeout_s=cfg.payments_timeout_s, retries=cfg.payments_retries, **extra
        )
        self.api = Api(self.catalog, self.store, self.spool, clock, self.log.child("api"))
        self.workers = [
            Worker(f"w{i + 1}", self.spool, self.store, payments, clock, self.log.child("worker")) for i in range(cfg.workers)
        ]
        self._background: list[asyncio.Task] = []
        self._worker_tasks: list[asyncio.Task] = []

    async def start(self) -> None:
        self.log.info("starting orderd", version=self.config.version, workers=self.config.workers)
        try:
            await self._metrics.connect(self.config.statsd_addr)
        except OSError as exc:
            self.log.error("metrics: cannot connect to statsd", addr=self.config.statsd_addr, error=str(exc))
        try:
            pending = self.spool.restore()
            await self.catalog.warm()
        except Exception as exc:
            self.log.exception("startup failed", exc)
            raise
        self._background = [
            asyncio.ensure_future(self.spool.flush_loop()),
            asyncio.ensure_future(self.catalog.refresh_loop()),
        ]
        self._worker_tasks = [asyncio.ensure_future(w.run()) for w in self.workers]
        self.log.info("ready", pending_jobs=pending, catalog_version=self.catalog.version)

    async def shutdown(self) -> None:
        """SIGTERM: stop taking requests, let workers finish their current job, flush the spool."""
        self.api.accepting = False
        for task in self._background:
            task.cancel()
        busy = sum(w.busy for w in self.workers)
        self.log.info("shutdown requested, draining", in_flight=busy)
        self.spool.closed = True
        await asyncio.gather(*self._worker_tasks, return_exceptions=True)
        self.spool.close()
        self.log.info("shutdown complete")

    def kill(self) -> None:
        """What SIGKILL does: everything stops where it is. Nothing is flushed."""
        for task in self._background + self._worker_tasks:
            task.cancel()
