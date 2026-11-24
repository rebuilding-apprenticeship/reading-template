"""Orders, kept in the orders database."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from .clock import Clock
from .logs import Logger

SLOW_QUERY_MS = 500


@dataclass
class Order:
    id: str
    customer: str
    lines: list[tuple[str, int]]
    total_cents: int
    status: str = "pending"
    charge_id: str | None = None
    history: list[str] = field(default_factory=list)


class Database(Protocol):
    async def incr(self, name: str) -> int: ...
    async def get(self, key: str) -> Order | None: ...
    async def put(self, key: str, value: Order) -> None: ...


class OrderStore:
    def __init__(self, db: Database, clock: Clock, log: Logger) -> None:
        self._db = db
        self._clock = clock
        self._log = log

    async def _timed(self, what: str, aw):
        started = self._clock.monotonic()
        result = await aw
        ms = round((self._clock.monotonic() - started) * 1000)
        if ms > SLOW_QUERY_MS:
            self._log.warn("slow query", query=what, ms=ms)
        return result

    async def next_id(self) -> str:
        return f"o-{await self._timed('next_id', self._db.incr('order_seq'))}"

    async def insert(self, order: Order) -> None:
        await self._timed("insert", self._db.put(order.id, order))

    async def get(self, order_id: str) -> Order | None:
        return await self._timed("get", self._db.get(order_id))

    async def mark_paid(self, order_id: str, charge_id: str) -> None:
        order = await self.get(order_id)
        order.status = "paid"
        order.charge_id = charge_id
        order.history.append(f"paid {charge_id}")
        await self._timed("update", self._db.put(order_id, order))

    async def mark_failed(self, order_id: str, reason: str) -> None:
        order = await self.get(order_id)
        order.status = "failed"
        order.history.append(f"failed {reason}")
        await self._timed("update", self._db.put(order_id, order))
