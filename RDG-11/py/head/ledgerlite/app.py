"""Wiring: open the database, run the migrations, build the ledger and the API."""

from __future__ import annotations

import time
from collections.abc import Callable

from .api import Api
from .db import Database
from .fx import CachedRates, TableRates
from .service import Ledger, utc_now

FX_CACHE_TTL_SECONDS = 300.0


def create_app(db_path: str = ":memory:", clock: Callable[[], str] = utc_now,
               monotonic: Callable[[], float] = time.monotonic) -> Api:
    db = Database(db_path)
    db.migrate()
    table = TableRates(db, clock)
    rates = CachedRates(table, FX_CACHE_TTL_SECONDS, monotonic)
    return Api(Ledger(db, rates, clock), table)
