"""Fixtures: a fresh in-memory ledger with a fixed clock, and the API in front of it."""

from __future__ import annotations

import sys
from decimal import Decimal
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ledgerlite.app import create_app  # noqa: E402

NOW = "2026-11-16T09:30:00Z"


class FakeMonotonic:
    """A monotonic clock the test moves by hand."""

    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


@pytest.fixture
def monotonic():
    return FakeMonotonic()


@pytest.fixture
def api(monotonic):
    return create_app(":memory:", clock=lambda: NOW, monotonic=monotonic)


@pytest.fixture
def ledger(api):
    return api.ledger


@pytest.fixture
def rates(api):
    """The fx_rates table, with the rates the multi-currency tests use."""
    table = api.rates
    table.set_rate("USD", "EUR", Decimal("0.92"))
    table.set_rate("GBP", "USD", Decimal("1.27"))
    table.set_rate("EUR", "USD", Decimal("1.5"))
    table.set_rate("JPY", "USD", Decimal("0.0068"))
    return table


@pytest.fixture
def funded(ledger):
    """Two accounts: alice with 100.00, bob with nothing."""
    alice = ledger.open_account("alice")["id"]
    bob = ledger.open_account("bob")["id"]
    ledger.deposit(alice, 10_000)
    return alice, bob
