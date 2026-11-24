"""Proration: what part of a period's price is left after a given day."""

from __future__ import annotations

from datetime import date

# Billing periods are a month long, and we bill every month as 30 days, the same way
# the invoicing job does, so the numbers on a switch match the numbers on the invoice.
DAYS_PER_PERIOD = 30


def days_left(period_end: date, today: date) -> int:
    """Whole days from today (inclusive) to the end of the period (exclusive)."""
    return max(0, (period_end - today).days)


def prorate(price: int, days: int) -> int:
    """The share of `price` (cents) for `days` days of a period, rounded down to the cent."""
    if days <= 0:
        return 0
    return price * days // DAYS_PER_PERIOD
