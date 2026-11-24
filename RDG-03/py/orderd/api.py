"""HTTP handlers. The HTTP server itself (not part of this excerpt) calls Api.handle."""

from __future__ import annotations

from dataclasses import dataclass

from .catalog import Catalog
from .clock import Clock
from .logs import Logger
from .spool import Spool
from .store import Order, OrderStore

MAX_LINES = 50


class BadRequest(Exception):
    pass


@dataclass(frozen=True)
class Line:
    sku: str
    qty: int


class Api:
    def __init__(self, catalog: Catalog, store: OrderStore, spool: Spool, clock: Clock, log: Logger) -> None:
        self._catalog = catalog
        self._store = store
        self._spool = spool
        self._clock = clock
        self._log = log
        self.accepting = True

    async def handle(self, method: str, path: str, body: dict | None, req_id: str) -> tuple[int, dict]:
        route = f"{method} {path}"
        if not self.accepting:
            return 503, {"error": "shutting down"}
        try:
            if method == "POST" and path == "/orders":
                return await self.create_order(body or {}, req_id)
            if method == "GET" and path.startswith("/orders/"):
                return await self.get_order(path.removeprefix("/orders/"))
            return 404, {"error": "no such route"}
        except BadRequest as exc:
            self._log.info("bad request", req=req_id, route=route, error=str(exc))
            return 400, {"error": str(exc)}
        except Exception as exc:
            self._log.exception("request failed", exc, req=req_id, route=route, status=500)
            return 500, {"error": "internal error"}

    async def create_order(self, body: dict, req_id: str) -> tuple[int, dict]:
        lines = _parse_lines(body)
        unknown = [line.sku for line in lines if not self._catalog.knows(line.sku)]
        if unknown:
            raise BadRequest(f"unknown sku: {', '.join(unknown)}")
        order_id = await self._store.next_id()
        total = sum(self._price(line) for line in lines)
        order = Order(order_id, str(body.get("customer", "")), [(l.sku, l.qty) for l in lines], total)
        await self._store.insert(order)
        self._spool.put(order_id)
        self._log.info("order created", order=order_id, req=req_id, total_cents=total)
        return 201, {"id": order_id, "total_cents": total, "status": order.status}

    async def get_order(self, order_id: str) -> tuple[int, dict]:
        order = await self._store.get(order_id)
        if order is None:
            return 404, {"error": "no such order"}
        return 200, {"id": order.id, "status": order.status, "total_cents": order.total_cents}

    def _price(self, line: Line) -> int:
        product = self._catalog.get(line.sku)
        return product.price_cents * line.qty


def _parse_lines(body: dict) -> list[Line]:
    raw = body.get("lines")
    if not isinstance(raw, list) or not raw:
        raise BadRequest("lines must be a non-empty list")
    if len(raw) > MAX_LINES:
        raise BadRequest(f"at most {MAX_LINES} lines")
    lines = []
    for item in raw:
        sku, qty = item.get("sku"), item.get("qty", 1)
        if not isinstance(sku, str) or not isinstance(qty, int) or qty < 1:
            raise BadRequest(f"bad line: {item!r}")
        lines.append(Line(sku, qty))
    return lines
