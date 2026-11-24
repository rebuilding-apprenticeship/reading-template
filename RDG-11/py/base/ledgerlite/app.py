"""Wiring: open the database, run the migrations, build the ledger and the API."""

from __future__ import annotations

from collections.abc import Callable

from .api import Api
from .db import Database
from .service import Ledger, utc_now


def create_app(db_path: str = ":memory:", clock: Callable[[], str] = utc_now) -> Api:
    db = Database(db_path)
    db.migrate()
    return Api(Ledger(db, clock))
