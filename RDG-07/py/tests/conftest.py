"""Shared fixtures for the pool's tests."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pool import FakeDatabase, Pool, PoolConfig  # noqa: E402


class FakeClock:
    """A monotonic clock that only moves when a test says so."""

    def __init__(self, start: float = 5000.0) -> None:
        self.now = start

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


@pytest.fixture
def db():
    return FakeDatabase()


@pytest.fixture
def make_pool(db):
    pools = []

    def make(clock=None, **settings):
        settings.setdefault("min_idle", 0)
        kwargs = {"clock": clock} if clock is not None else {}
        pool = Pool(db.connect, PoolConfig(**settings), start_reaper=False, **kwargs)
        pools.append(pool)
        return pool

    yield make
    for pool in pools:
        pool.close()
