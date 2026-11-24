"""The JSON API: routes, request validation, and errors as status codes. No business rules here."""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from .errors import LedgerError, UnsupportedCurrency, ValidationError
from .fx import TableRates
from .money import DEFAULT_CURRENCY, parse_amount
from .service import Ledger

SUPPORTED_CURRENCIES = ("USD", "EUR", "GBP", "CHF", "JPY")


@dataclass
class Response:
    status: int
    body: dict | list


class Api:
    def __init__(self, ledger: Ledger, rates: TableRates) -> None:
        self.ledger = ledger
        self.rates = rates
        self.routes: list[tuple[str, re.Pattern, Callable]] = [
            ("POST", re.compile(r"/accounts"), self.open_account),
            ("GET", re.compile(r"/accounts/(\d+)"), self.get_account),
            ("POST", re.compile(r"/accounts/(\d+)/close"), self.close_account),
            ("POST", re.compile(r"/accounts/(\d+)/deposits"), self.deposit),
            ("GET", re.compile(r"/accounts/(\d+)/statement"), self.statement),
            ("POST", re.compile(r"/transfers"), self.create_transfer),
            ("GET", re.compile(r"/transfers/(\d+)"), self.get_transfer),
            ("GET", re.compile(r"/fx/quote"), self.quote),
            ("PUT", re.compile(r"/fx/rates/([A-Z]{3})/([A-Z]{3})"), self.set_rate),
        ]

    def handle(self, method: str, path: str, body: dict | None = None, headers: dict | None = None) -> Response:
        path, _, query = path.partition("?")
        params = dict(p.split("=", 1) for p in query.split("&") if "=" in p)
        for verb, pattern, handler in self.routes:
            m = pattern.fullmatch(path)
            if m and verb == method:
                try:
                    return handler(*m.groups(), body=body or {}, headers=headers or {}, params=params)
                except LedgerError as e:
                    return Response(e.status, {"error": str(e)})
        return Response(404, {"error": f"no route for {method} {path}"})

    def open_account(self, *, body, **_) -> Response:
        name = body.get("name")
        if not isinstance(name, str):
            raise ValidationError("name is required")
        currency = _currency(body.get("currency", DEFAULT_CURRENCY))
        return Response(201, self.ledger.open_account(name, bool(body.get("allow_overdraft", False)), currency))

    def get_account(self, account_id, **_) -> Response:
        return Response(200, self.ledger.get_account(int(account_id)))

    def close_account(self, account_id, **_) -> Response:
        return Response(200, self.ledger.close_account(int(account_id)))

    def deposit(self, account_id, *, body, headers, **_) -> Response:
        currency = self.ledger.currency_of(int(account_id))
        amount = parse_amount(body.get("amount"), currency)
        transfer, created = self.ledger.deposit(int(account_id), amount, _key(headers))
        return Response(201 if created else 200, transfer)

    def create_transfer(self, *, body, headers, **_) -> Response:
        source, target = body.get("from"), body.get("to")
        if not isinstance(source, int) or not isinstance(target, int):
            raise ValidationError("from and to must be account ids")
        currency = _currency(body.get("currency") or self.ledger.currency_of(source))
        transfer, created = self.ledger.transfer(source, target, parse_amount(body.get("amount"), currency), currency,
                                                 _key(headers), memo=str(body.get("memo", "")))
        return Response(201 if created else 200, transfer)

    def get_transfer(self, transfer_id, **_) -> Response:
        return Response(200, self.ledger.get_transfer(int(transfer_id)))

    def statement(self, account_id, *, params, **_) -> Response:
        limit = min(max(int(params.get("limit", "50")), 1), 200) if params.get("limit", "50").isdigit() else 50
        return Response(200, {"entries": self.ledger.statement(int(account_id), limit)})

    def quote(self, *, params, **_) -> Response:
        source, target = _currency(params.get("from")), _currency(params.get("to"))
        return Response(200, self.ledger.quote(source, target, params.get("amount", "")))

    def set_rate(self, base, quote, *, body, **_) -> Response:
        try:
            rate = Decimal(str(body.get("rate")))
        except InvalidOperation:
            raise ValidationError("rate must be a decimal string such as \"0.92\"") from None
        self.rates.set_rate(_currency(base), _currency(quote), rate)
        return Response(200, {"base": base, "quote": quote, "rate": str(rate)})


def _currency(value: object) -> str:
    if value not in SUPPORTED_CURRENCIES:
        raise UnsupportedCurrency(f"currency must be one of {', '.join(SUPPORTED_CURRENCIES)}")
    return str(value)


def _key(headers: dict) -> str | None:
    key = {k.lower(): v for k, v in headers.items()}.get("idempotency-key")
    if key is not None and not (1 <= len(key) <= 128):
        raise ValidationError("Idempotency-Key must be 1 to 128 characters")
    return key
