"""Amounts: integers in the currency's minor unit inside, decimal strings at the edges. Never floats.

The minor unit depends on the currency: cents for USD and EUR, pence for GBP, whole yen for JPY.
EXPONENTS says how many decimal places each supported currency has.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_EVEN, ROUND_HALF_UP, Decimal, InvalidOperation

from .errors import UnsupportedCurrency, ValidationError

EXPONENTS = {"USD": 2, "EUR": 2, "GBP": 2, "CHF": 2, "JPY": 0}
DEFAULT_CURRENCY = "USD"


@dataclass(frozen=True)
class Money:
    minor: int
    currency: str


def exponent(currency: str) -> int:
    try:
        return EXPONENTS[currency]
    except KeyError:
        raise UnsupportedCurrency(f"unsupported currency {currency!r}") from None


def parse_amount(text: object, currency: str = DEFAULT_CURRENCY) -> int:
    """'12.34' -> 1234 for USD, '1500' -> 1500 for JPY. The amount must be a string, positive, with no
    more decimal places than the currency has."""
    if not isinstance(text, str):
        raise ValidationError("amount must be a string such as \"12.34\"")
    try:
        value = Decimal(text.strip())
    except InvalidOperation:
        raise ValidationError(f"amount {text!r} is not a number") from None
    if not value.is_finite() or value <= 0:
        raise ValidationError("amount must be greater than zero")
    places = exponent(currency)
    if value != value.quantize(Decimal(1).scaleb(-places)):
        raise ValidationError(f"amount has more than {places} decimal places for {currency}")
    return int(value.scaleb(places))


def format_minor(minor: int, currency: str = DEFAULT_CURRENCY) -> str:
    """1234 USD -> '12.34', 1500 JPY -> '1500', -5 EUR -> '-0.05'."""
    places = exponent(currency)
    sign = "-" if minor < 0 else ""
    if places == 0:
        return f"{sign}{abs(minor)}"
    unit = 10**places
    return f"{sign}{abs(minor) // unit}.{abs(minor) % unit:0{places}d}"


def format_cents(cents: int) -> str:
    """Kept for existing callers: USD cents."""
    return format_minor(cents, "USD")


def convert(amount: Money, to: str, rate: Decimal) -> Money:
    """amount in the currency `to`, at `rate` units of `to` per unit of amount.currency.

    Rounds half to even (banker's rounding) to the minor unit of `to`, so that rounding errors don't
    drift in one direction over many conversions."""
    if amount.currency == to:
        return amount
    major = Decimal(amount.minor).scaleb(-exponent(to))
    minor = (major * rate).scaleb(exponent(to)).quantize(Decimal(1), rounding=ROUND_HALF_EVEN)
    return Money(int(minor), to)


def display(value: Decimal, currency: str) -> str:
    """A decimal amount for people, rounded to the currency's minor unit."""
    return str(value.quantize(Decimal(1).scaleb(-exponent(currency)), rounding=ROUND_HALF_UP))
