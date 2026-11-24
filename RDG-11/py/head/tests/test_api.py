"""The API: status codes, validation, idempotency headers."""

from __future__ import annotations


def _accounts(api):
    alice = api.handle("POST", "/accounts", {"name": "alice"}).body["id"]
    bob = api.handle("POST", "/accounts", {"name": "bob"}).body["id"]
    api.handle("POST", f"/accounts/{alice}/deposits", {"amount": "100.00"})
    return alice, bob


def test_open_and_read_account(api):
    created = api.handle("POST", "/accounts", {"name": "alice"})
    assert created.status == 201
    got = api.handle("GET", f"/accounts/{created.body['id']}")
    assert got.status == 200 and got.body["balance"] == "0.00"


def test_transfer_then_statement(api):
    alice, bob = _accounts(api)
    r = api.handle("POST", "/transfers", {"from": alice, "to": bob, "amount": "12.50", "memo": "lunch"})
    assert r.status == 201 and r.body["amount"] == "12.50"
    entries = api.handle("GET", f"/accounts/{bob}/statement").body["entries"]
    assert entries[0]["amount"] == "12.50" and entries[0]["counterparty"] == alice


def test_retry_returns_200_and_the_same_transfer(api):
    alice, bob = _accounts(api)
    body = {"from": alice, "to": bob, "amount": "5.00"}
    first = api.handle("POST", "/transfers", body, {"Idempotency-Key": "abc"})
    again = api.handle("POST", "/transfers", body, {"idempotency-key": "abc"})
    assert (first.status, again.status) == (201, 200) and again.body == first.body


def test_reused_key_with_another_amount_is_409(api):
    alice, bob = _accounts(api)
    api.handle("POST", "/transfers", {"from": alice, "to": bob, "amount": "5.00"}, {"Idempotency-Key": "abc"})
    r = api.handle("POST", "/transfers", {"from": alice, "to": bob, "amount": "6.00"}, {"Idempotency-Key": "abc"})
    assert r.status == 409


def test_amount_must_be_a_string(api):
    alice, bob = _accounts(api)
    r = api.handle("POST", "/transfers", {"from": alice, "to": bob, "amount": 5.0})
    assert r.status == 400 and "string" in r.body["error"]


def test_insufficient_funds_is_422(api):
    alice, bob = _accounts(api)
    r = api.handle("POST", "/transfers", {"from": bob, "to": alice, "amount": "0.01"})
    assert r.status == 422


def test_unknown_route_and_account(api):
    assert api.handle("GET", "/nope").status == 404
    assert api.handle("GET", "/accounts/42").status == 404
