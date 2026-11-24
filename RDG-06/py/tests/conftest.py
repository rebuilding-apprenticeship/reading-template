"""Shared fixtures for the crmsync tests.

The package is imported from .. (RDG-06/py) unless RDG06_IMPL points at another directory
containing a crmsync package. The exercise checks use that to run tests against other builds.
The fake CRM always comes from ../sandbox.
"""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
if os.environ.get("RDG06_IMPL"):
    sys.path.insert(0, os.environ["RDG06_IMPL"])

# Run every test in UTC so results don't depend on the developer's timezone.
os.environ["TZ"] = "UTC"
if hasattr(time, "tzset"):
    time.tzset()

from crmsync import CrmClient, CustomerStore, CustomerSync, TokenBucket  # noqa: E402
from sandbox.fake_crm import FakeCrm  # noqa: E402

START = 1794819600.0  # 2026-11-16T09:00:00Z


class FakeClock:
    """Wall-clock time that only moves when a test says so."""

    def __init__(self, start: float = START) -> None:
        self.now = start

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def crm(clock) -> FakeCrm:
    return FakeCrm(clock=clock)


@pytest.fixture
def sleeps() -> list[float]:
    """Every backoff sleep the client asked for, in seconds."""
    return []


@pytest.fixture
def make_client(crm, sleeps):
    def make(**kwargs) -> CrmClient:
        limiter = TokenBucket(rate=1000, capacity=1000)
        kwargs.setdefault("sleep", sleeps.append)
        kwargs.setdefault("jitter", lambda: 1.0)
        return CrmClient(crm, limiter, **kwargs)

    return make


@pytest.fixture
def store() -> CustomerStore:
    return CustomerStore(":memory:")


@pytest.fixture
def make_sync(make_client, store, clock):
    def make(per_page: int = 50, **client_kwargs) -> CustomerSync:
        return CustomerSync(make_client(**client_kwargs), store, per_page=per_page, clock=clock)

    return make
