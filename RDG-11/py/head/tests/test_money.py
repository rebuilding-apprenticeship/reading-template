"""Amounts in more than one currency: parsing, printing, converting."""

from __future__ import annotations

from decimal import Decimal

import pytest

from ledgerlite.errors import UnsupportedCurrency, ValidationError
from ledgerlite.money import Money, convert, display, format_minor, parse_amount


@pytest.mark.parametrize("text,currency,minor", [
    ("12.34", "USD", 1234), ("0.05", "EUR", 5), ("1500", "JPY", 1500), ("7", "GBP", 700), ("2.5", "CHF", 250),
])
def test_parse_by_currency(text, currency, minor):
    assert parse_amount(text, currency) == minor


def test_yen_have_no_decimal_places():
    with pytest.raises(ValidationError):
        parse_amount("10.5", "JPY")


def test_unknown_currency():
    with pytest.raises(UnsupportedCurrency):
        parse_amount("1.00", "XXX")


@pytest.mark.parametrize("minor,currency,text", [
    (1234, "USD", "12.34"), (-5, "EUR", "-0.05"), (1500, "JPY", "1500"), (0, "GBP", "0.00"),
])
def test_format_by_currency(minor, currency, text):
    assert format_minor(minor, currency) == text


def test_convert_usd_to_eur():
    assert convert(Money(10_000, "USD"), "EUR", Decimal("0.92")) == Money(9_200, "EUR")


def test_convert_same_currency_is_unchanged():
    assert convert(Money(123, "GBP"), "GBP", Decimal("1")) == Money(123, "GBP")


def test_convert_rounds_half_to_even():
    # 0.03 EUR at 1.5 is 0.045 USD: half a cent, rounded to the even cent.
    assert convert(Money(3, "EUR"), "USD", Decimal("1.5")) == Money(4, "USD")
    # 0.01 EUR at 1.5 is 0.015 USD: rounded to the even cent, 0.02.
    assert convert(Money(1, "EUR"), "USD", Decimal("1.5")) == Money(2, "USD")


def test_convert_jpy_to_usd():
    # 2,500 JPY at 0.0068 USD per yen.
    assert convert(Money(2_500, "JPY"), "USD", Decimal("0.0068")) == Money(17, "USD")


def test_display_rounds_to_the_minor_unit():
    assert display(Decimal("12.345"), "USD") == "12.35"
    assert display(Decimal("1499.6"), "JPY") == "1500"
