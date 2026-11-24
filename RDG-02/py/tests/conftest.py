"""Shared fixtures for the rate limiter's tests.

The library is imported from ../impl unless RDG02_IMPL points somewhere else.
(The exercise checks use that to run tests against other builds.)
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

IMPL = Path(os.environ.get("RDG02_IMPL") or Path(__file__).resolve().parents[1] / "impl")
sys.path.insert(0, str(IMPL))


class FakeClock:
    """A clock that only moves when a test says so. Starts at an arbitrary non-zero time."""

    def __init__(self, start: float = 1000.0) -> None:
        self.now = start

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def make_limiter(clock):
    """Build a RateLimiter wired to the fake clock: make_limiter(rate=1.0, burst=5, max_keys=...)."""
    from ratelimit import RateLimiter

    def make(rate: float = 1.0, burst: int = 5, **kwargs):
        return RateLimiter(rate, burst, clock=clock, **kwargs)

    return make


@pytest.fixture
def limiter(make_limiter):
    """The common case: 1 token per second, bursts of 5."""
    return make_limiter(rate=1.0, burst=5)


def drain(limiter, key: str) -> int:
    """Spend tokens one at a time until refused. Returns how many were allowed."""
    n = 0
    while limiter.allow(key):
        n += 1
        if n > 10_000:
            raise AssertionError("bucket never ran dry")
    return n
