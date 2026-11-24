"""Product catalog: SKU to name and price, cached from the catalog service."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from .clock import Clock
from .logs import Logger


@dataclass(frozen=True)
class Product:
    sku: str
    name: str
    price_cents: int


class CatalogUpstream(Protocol):
    async def fetch(self) -> dict:
        """{"version": int, "products": [{"sku", "name", "price_cents"}, ...]}"""


class Catalog:
    def __init__(self, upstream: CatalogUpstream, clock: Clock, log: Logger, refresh_s: float) -> None:
        self._upstream = upstream
        self._clock = clock
        self._log = log
        self._refresh_s = refresh_s
        self._by_sku: dict[str, Product] = {}
        self.skus: frozenset[str] = frozenset()
        self.version: int | None = None

    async def warm(self) -> None:
        await self._load()
        self._log.info("catalog warmed", version=self.version, products=len(self._by_sku))

    async def refresh_loop(self) -> None:
        while True:
            await self._clock.sleep(self._refresh_s)
            try:
                await self.refresh()
            except Exception as exc:
                self._log.exception("catalog refresh failed", exc)

    async def refresh(self) -> None:
        started = self._clock.monotonic()
        self._log.info("catalog refresh started", version=self.version)
        # Drop the old prices first, so nobody is charged a price the catalog has withdrawn.
        self._by_sku.clear()
        await self._load()
        ms = round((self._clock.monotonic() - started) * 1000)
        self._log.info("catalog refresh finished", version=self.version, products=len(self._by_sku), ms=ms)

    async def _load(self) -> None:
        snapshot = await self._upstream.fetch()
        for row in snapshot["products"]:
            self._by_sku[row["sku"]] = Product(row["sku"], row["name"], int(row["price_cents"]))
        self.skus = frozenset(self._by_sku)
        self.version = snapshot["version"]

    def knows(self, sku: str) -> bool:
        return sku in self.skus

    def get(self, sku: str) -> Product | None:
        return self._by_sku.get(sku)
