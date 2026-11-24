"""Amounts: integer cents inside, decimal strings at the edges. Never floats."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation

from .errors import ValidationError

CENT = Decimal("0.01")


def parse_amount(text: object) -> int:
    """'12.34' -> 1234. The amount must be a string, positive, with at most two decimal places."""
    if not isinstance(text, str):
        raise ValidationError("amount must be a string such as \"12.34\"")
    try:
        value = Decimal(text.strip())
    except InvalidOperation:
        raise ValidationError(f"amount {text!r} is not a number") from None
    if not value.is_finite() or value <= 0:
        raise ValidationError("amount must be greater than zero")
    if value != value.quantize(CENT):
        raise ValidationError("amount has more than two decimal places")
    return int(value * 100)


def format_cents(cents: int) -> str:
    """1234 -> '12.34', -5 -> '-0.05'."""
    sign = "-" if cents < 0 else ""
    return f"{sign}{abs(cents) // 100}.{abs(cents) % 100:02d}"
