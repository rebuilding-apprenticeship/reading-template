"""Accounts in different currencies, and transfers between them."""

from __future__ import annotations

import pytest

from ledgerlite.errors import Conflict, UnsupportedCurrency, ValidationError


def test_accounts_default_to_usd(ledger):
    assert ledger.open_account("alice")["currency"] == "USD"


def test_open_account_in_euros(ledger):
    account = ledger.open_account("berta", currency="EUR")
    assert account["currency"] == "EUR" and account["balance"] == "0.00"


def test_open_account_in_unknown_currency(ledger):
    with pytest.raises(UnsupportedCurrency):
        ledger.open_account("x", currency="XXX")


def test_deposit_in_account_currency(ledger):
    yen = ledger.open_account("kenji", currency="JPY")["id"]
    ledger.deposit(yen, 5_000)
    assert ledger.get_account(yen)["balance"] == "5000"


def test_usd_to_eur_transfer(ledger, rates, funded):
    alice, _ = funded
    berta = ledger.open_account("berta", currency="EUR")["id"]
    transfer, created = ledger.transfer(alice, berta, 5_000)
    assert created and transfer["currency"] == "USD" and transfer["amount"] == "50.00"
    assert ledger.balance(alice) == 5_000
    assert ledger.balance(berta) == 4_600


def test_amount_in_destination_currency(ledger, rates, funded):
    alice, _ = funded
    berta = ledger.open_account("berta", currency="EUR")["id"]
    ledger.transfer(alice, berta, 1_000, currency="EUR")
    assert ledger.balance(berta) == 1_000
    assert ledger.balance(alice) == 10_000 - 1_500


def test_amount_in_a_third_currency_is_rejected(ledger, rates, funded):
    alice, _ = funded
    berta = ledger.open_account("berta", currency="EUR")["id"]
    with pytest.raises(ValidationError):
        ledger.transfer(alice, berta, 1_000, currency="GBP")


def test_retry_of_a_cross_currency_transfer(ledger, rates, funded):
    alice, _ = funded
    berta = ledger.open_account("berta", currency="EUR")["id"]
    first, _ = ledger.transfer(alice, berta, 2_000, idempotency_key="fx-1")
    again, created = ledger.transfer(alice, berta, 2_000, idempotency_key="fx-1")
    assert not created and again == first
    assert ledger.balance(berta) == 1_840


def test_reused_key_with_another_amount_still_conflicts(ledger, rates, funded):
    alice, _ = funded
    berta = ledger.open_account("berta", currency="EUR")["id"]
    ledger.transfer(alice, berta, 2_000, idempotency_key="fx-1")
    with pytest.raises(Conflict):
        ledger.transfer(alice, berta, 2_500, idempotency_key="fx-1")


def test_statement_shows_currency(ledger, rates, funded):
    alice, _ = funded
    berta = ledger.open_account("berta", currency="EUR")["id"]
    ledger.transfer(alice, berta, 5_000)
    entry = ledger.statement(berta)[0]
    assert entry["currency"] == "EUR" and entry["amount"] == "46.00"


def test_api_transfer_with_currency(api, rates):
    alice = api.handle("POST", "/accounts", {"name": "alice"}).body["id"]
    berta = api.handle("POST", "/accounts", {"name": "berta", "currency": "EUR"}).body["id"]
    api.handle("POST", f"/accounts/{alice}/deposits", {"amount": "100.00"})
    r = api.handle("POST", "/transfers", {"from": alice, "to": berta, "amount": "10.00", "currency": "EUR"})
    assert r.status == 201 and r.body["currency"] == "EUR"
    assert api.handle("GET", f"/accounts/{berta}").body["balance"] == "10.00"


def test_api_rejects_unknown_currency(api):
    r = api.handle("POST", "/accounts", {"name": "x", "currency": "DOGE"})
    assert r.status == 400


def test_api_quote(api, rates):
    r = api.handle("GET", "/fx/quote?from=EUR&to=USD&amount=0.03")
    assert r.status == 200 and r.body["converted"] == "0.05"


def test_api_set_rate(api):
    r = api.handle("PUT", "/fx/rates/USD/CHF", {"rate": "0.88"})
    assert r.status == 200
    assert api.handle("GET", "/fx/quote?from=USD&to=CHF&amount=10.00").body["converted"] == "8.80"


def test_api_quote_without_rate_is_503(api):
    assert api.handle("GET", "/fx/quote?from=CHF&to=JPY&amount=1.00").status == 503
