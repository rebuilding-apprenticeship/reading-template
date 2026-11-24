"""Exchange rates: the table and the cache in front of it."""

from __future__ import annotations

from decimal import Decimal

import pytest

from ledgerlite.errors import RateUnavailable, ValidationError
from ledgerlite.fx import CachedRates


class CountingRates:
    def __init__(self, value: str) -> None:
        self.value = Decimal(value)
        self.calls = 0

    def rate(self, base: str, quote: str) -> Decimal:
        self.calls += 1
        return self.value


def test_rate_from_the_table(rates):
    assert rates.rate("USD", "EUR") == Decimal("0.92")


def test_same_currency_is_one(rates):
    assert rates.rate("CHF", "CHF") == Decimal(1)


def test_inverse_rate_is_derived(api):
    api.rates.set_rate("USD", "GBP", Decimal("0.8"))
    assert api.rates.rate("GBP", "USD") == Decimal("1.25")


def test_missing_rate(api):
    with pytest.raises(RateUnavailable):
        api.rates.rate("CHF", "JPY")


def test_rate_must_be_positive(api):
    with pytest.raises(ValidationError):
        api.rates.set_rate("USD", "EUR", Decimal("0"))


def test_set_rate_replaces_the_old_one(api):
    api.rates.set_rate("USD", "EUR", Decimal("0.92"))
    api.rates.set_rate("USD", "EUR", Decimal("0.93"))
    assert api.rates.rate("USD", "EUR") == Decimal("0.93")


def test_cache_reads_the_source_once(monotonic):
    source = CountingRates("0.92")
    cache = CachedRates(source, 300, monotonic)
    assert cache.rate("USD", "EUR") == cache.rate("USD", "EUR") == Decimal("0.92")
    assert source.calls == 1


def test_cache_keeps_pairs_apart(monotonic):
    source = CountingRates("0.92")
    cache = CachedRates(source, 300, monotonic)
    cache.rate("USD", "EUR")
    cache.rate("EUR", "USD")
    assert source.calls == 2


def test_clear_empties_the_cache(monotonic):
    source = CountingRates("0.92")
    cache = CachedRates(source, 300, monotonic)
    cache.rate("USD", "EUR")
    cache.clear()
    cache.rate("USD", "EUR")
    assert source.calls == 2
