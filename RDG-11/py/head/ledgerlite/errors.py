"""Errors the service raises. The API turns each into its status code."""

from __future__ import annotations


class LedgerError(Exception):
    status = 500


class ValidationError(LedgerError):
    status = 400


class UnsupportedCurrency(ValidationError):
    pass


class NotFound(LedgerError):
    status = 404


class Conflict(LedgerError):
    status = 409


class InsufficientFunds(LedgerError):
    status = 422


class RateUnavailable(LedgerError):
    """No exchange rate for a currency pair. Retrying later may work."""

    status = 503
