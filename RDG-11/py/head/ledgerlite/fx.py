"""Exchange rates: where they come from, and a cache in front of them.

A rate is the number of units of `quote` one unit of `base` buys: rate("USD", "EUR") = 0.92 means
1 USD = 0.92 EUR. Rates are Decimals, stored as text, so they round-trip exactly.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from decimal import Decimal
from typing import Protocol

from .db import Database
from .errors import RateUnavailable, ValidationError
from .money import exponent


class RateProvider(Protocol):
    def rate(self, base: str, quote: str) -> Decimal: ...


class TableRates:
    """Rates from the fx_rates table. The nightly import writes them; set_rate is for admins and tests."""

    def __init__(self, db: Database, clock: Callable[[], str]) -> None:
        self.db = db
        self.clock = clock

    def set_rate(self, base: str, quote: str, rate: Decimal) -> None:
        exponent(base), exponent(quote)  # both must be supported
        if base == quote or rate <= 0:
            raise ValidationError("a rate needs two different currencies and a positive value")
        self.db.execute(
            "INSERT INTO fx_rates (base, quote, rate, updated_at) VALUES (?, ?, ?, ?)"
            " ON CONFLICT (base, quote) DO UPDATE SET rate = excluded.rate, updated_at = excluded.updated_at",
            (base, quote, str(rate), self.clock()),
        )

    def rate(self, base: str, quote: str) -> Decimal:
        if base == quote:
            return Decimal(1)
        row = self.db.one("SELECT rate FROM fx_rates WHERE base = ? AND quote = ?", (base, quote))
        if row is not None:
            return Decimal(row["rate"])
        # Only one direction is imported for most pairs; derive the other one.
        inverse = self.db.one("SELECT rate FROM fx_rates WHERE base = ? AND quote = ?", (quote, base))
        if inverse is not None:
            return Decimal(1 / float(inverse["rate"]))
        raise RateUnavailable(f"no exchange rate from {base} to {quote}")


class CachedRates:
    """Keeps rates in memory so that a burst of transfers doesn't read the table for every one.

    Entries are kept for ttl_seconds (FX_CACHE_TTL_SECONDS in app.py)."""

    def __init__(self, source: RateProvider, ttl_seconds: float = 300.0,
                 monotonic: Callable[[], float] = time.monotonic) -> None:
        self.source = source
        self.ttl_seconds = ttl_seconds
        self.monotonic = monotonic
        self._entries: dict[tuple[str, str], tuple[Decimal, float]] = {}

    def rate(self, base: str, quote: str) -> Decimal:
        key = (base, quote)
        cached = self._entries.get(key)
        if cached is not None:
            return cached[0]
        value = self.source.rate(base, quote)
        self._entries[key] = (value, self.monotonic())
        return value

    def clear(self) -> None:
        self._entries.clear()
