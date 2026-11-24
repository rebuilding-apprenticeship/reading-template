"""The ledger's rules: balances, transfers, overdrafts, idempotency, closing."""

from __future__ import annotations

import pytest

from ledgerlite.errors import Conflict, InsufficientFunds, NotFound, ValidationError
from ledgerlite.money import format_cents, parse_amount


def test_new_account_has_zero_balance(ledger):
    account = ledger.open_account("alice")
    assert account["balance_minor"] == 0 and account["balance"] == "0.00"


def test_names_are_unique(ledger):
    ledger.open_account("alice")
    with pytest.raises(Conflict):
        ledger.open_account("alice")


def test_transfer_moves_money(ledger, funded):
    alice, bob = funded
    transfer, created = ledger.transfer(alice, bob, 2_550)
    assert created and transfer["amount"] == "25.50"
    assert ledger.balance(alice) == 7_450 and ledger.balance(bob) == 2_550


def test_entries_sum_to_zero(ledger, funded):
    alice, bob = funded
    ledger.transfer(alice, bob, 1_234)
    ledger.transfer(bob, alice, 34)
    assert ledger.db.one("SELECT SUM(amount_minor) FROM entries")[0] == 0


def test_no_overdraft(ledger, funded):
    alice, bob = funded
    with pytest.raises(InsufficientFunds):
        ledger.transfer(alice, bob, 10_001)
    assert ledger.balance(alice) == 10_000


def test_overdraft_when_allowed(ledger, funded):
    alice, _ = funded
    ops = ledger.open_account("ops", allow_overdraft=True)["id"]
    ledger.transfer(ops, alice, 500)
    assert ledger.balance(ops) == -500


def test_retry_with_same_key_moves_money_once(ledger, funded):
    alice, bob = funded
    first, created = ledger.transfer(alice, bob, 1_000, idempotency_key="k1")
    again, created_again = ledger.transfer(alice, bob, 1_000, idempotency_key="k1")
    assert created and not created_again and again == first
    assert ledger.balance(bob) == 1_000


def test_same_key_different_request_is_a_conflict(ledger, funded):
    alice, bob = funded
    ledger.transfer(alice, bob, 1_000, idempotency_key="k1")
    with pytest.raises(Conflict):
        ledger.transfer(alice, bob, 2_000, idempotency_key="k1")


def test_cannot_transfer_to_self(ledger, funded):
    alice, _ = funded
    with pytest.raises(ValidationError):
        ledger.transfer(alice, alice, 100)


def test_close_needs_zero_balance(ledger, funded):
    alice, bob = funded
    with pytest.raises(Conflict):
        ledger.close_account(alice)
    assert ledger.close_account(bob)["closed"]
    with pytest.raises(Conflict):
        ledger.transfer(alice, bob, 100)


def test_unknown_account(ledger):
    with pytest.raises(NotFound):
        ledger.get_account(999)


@pytest.mark.parametrize("text,cents", [("12.34", 1234), ("0.01", 1), ("7", 700), (" 3.5 ", 350)])
def test_parse_amount(text, cents):
    assert parse_amount(text) == cents


@pytest.mark.parametrize("text", ["0", "-1.00", "1.001", "abc", "NaN", 12.5])
def test_parse_amount_rejects(text):
    with pytest.raises(ValidationError):
        parse_amount(text)


def test_format_cents():
    assert [format_cents(c) for c in (0, 5, 1234, -5)] == ["0.00", "0.05", "12.34", "-0.05"]
