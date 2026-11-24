"""Fixtures: a fresh in-memory ledger with a fixed clock, and the API in front of it."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ledgerlite.app import create_app  # noqa: E402

NOW = "2026-11-16T09:30:00Z"


@pytest.fixture
def api():
    return create_app(":memory:", clock=lambda: NOW)


@pytest.fixture
def ledger(api):
    return api.ledger


@pytest.fixture
def funded(ledger):
    """Two accounts: alice with 100.00, bob with nothing."""
    alice = ledger.open_account("alice")["id"]
    bob = ledger.open_account("bob")["id"]
    ledger.deposit(alice, 10_000)
    return alice, bob
