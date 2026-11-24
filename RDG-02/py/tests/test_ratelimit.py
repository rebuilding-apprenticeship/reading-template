"""Tests for ratelimit.RateLimiter."""

from __future__ import annotations

import dataclasses

import pytest

from conftest import drain
from ratelimit import Decision, RateLimiter


# --- construction --------------------------------------------------------------


@pytest.mark.parametrize("rate", [0, -1, -0.5])
def test_rejects_non_positive_rate(rate):
    with pytest.raises(ValueError):
        RateLimiter(rate, 5)


@pytest.mark.parametrize("burst", [0, -3])
def test_rejects_burst_below_one(burst):
    with pytest.raises(ValueError):
        RateLimiter(1.0, burst)


def test_rejects_max_keys_below_one():
    with pytest.raises(ValueError):
        RateLimiter(1.0, 5, max_keys=0)


def test_accepts_fractional_rate(make_limiter, clock):
    lim = make_limiter(rate=0.5, burst=1)
    assert lim.allow("k")
    assert not lim.allow("k")
    clock.advance(2)
    assert lim.allow("k")


def test_new_limiter_tracks_no_keys(limiter):
    assert len(limiter) == 0


def test_works_with_the_default_clock():
    lim = RateLimiter(1.0, 2)
    assert lim.allow("k")
    assert lim.allow("k")
    assert not lim.allow("k")


# --- spending tokens -----------------------------------------------------------


def test_new_key_starts_full(limiter):
    assert drain(limiter, "k") == 5


def test_remaining_counts_down(limiter):
    assert [limiter.acquire("k").remaining for _ in range(5)] == [4, 3, 2, 1, 0]


def test_allowed_decision_has_zero_retry_after(limiter):
    d = limiter.acquire("k")
    assert d.allowed
    assert d.retry_after == 0.0


def test_denied_decision_reports_wait(make_limiter):
    lim = make_limiter(rate=2.0, burst=1)
    lim.acquire("k")
    d = lim.acquire("k")
    assert not d.allowed
    assert d.remaining == 0
    assert d.retry_after == pytest.approx(0.5)


@pytest.mark.parametrize(
    "rate, cost, expected",
    [(1.0, 1, 1.0), (2.0, 1, 0.5), (4.0, 2, 0.5), (0.5, 1, 2.0), (10.0, 3, 0.3)],
)
def test_retry_after_is_time_to_refill_cost(make_limiter, rate, cost, expected):
    lim = make_limiter(rate=rate, burst=3)
    drain(lim, "k")
    assert lim.acquire("k", cost).retry_after == pytest.approx(expected)


def test_denied_request_does_not_consume(make_limiter, clock):
    lim = make_limiter(rate=1.0, burst=3)
    lim.acquire("k", 3)
    clock.advance(1)
    assert not lim.allow("k", 2)
    assert lim.allow("k", 1)


def test_allow_agrees_with_acquire(make_limiter):
    a, b = make_limiter(), make_limiter()
    for _ in range(7):
        assert a.allow("k") == b.acquire("k").allowed


@pytest.mark.parametrize("cost", [1, 2, 3, 4, 5])
def test_cost_takes_that_many_tokens(limiter, cost):
    d = limiter.acquire("k", cost)
    assert d.allowed
    assert d.remaining == 5 - cost


@pytest.mark.parametrize("cost", [0, -1])
def test_rejects_cost_below_one(limiter, cost):
    with pytest.raises(ValueError):
        limiter.acquire("k", cost)


def test_cost_above_remaining_is_refused_whole(limiter):
    limiter.acquire("k", 3)
    d = limiter.acquire("k", 3)
    assert not d.allowed
    assert d.remaining == 2
    assert limiter.acquire("k", 2).allowed


# --- refilling over time -------------------------------------------------------


def test_refills_at_rate(make_limiter, clock):
    lim = make_limiter(rate=2.0, burst=5)
    drain(lim, "k")
    clock.advance(1)
    assert drain(lim, "k") == 2


def test_refill_is_capped_at_burst(limiter, clock):
    drain(limiter, "k")
    clock.advance(1000)
    assert drain(limiter, "k") == 5


def test_partial_token_is_not_enough(limiter, clock):
    drain(limiter, "k")
    clock.advance(0.5)
    d = limiter.acquire("k")
    assert not d.allowed
    assert d.retry_after == pytest.approx(0.5)


@pytest.mark.parametrize("rate", [1.0, 3.0, 7.0])
def test_waiting_retry_after_is_enough(make_limiter, clock, rate):
    lim = make_limiter(rate=rate, burst=2)
    drain(lim, "k")
    clock.advance(lim.acquire("k").retry_after)
    assert lim.allow("k")


def test_no_time_passing_means_no_refill(limiter):
    drain(limiter, "k")
    assert not limiter.allow("k")
    assert not limiter.allow("k")


@pytest.mark.parametrize("elapsed, allowed", [(0, 0), (1, 1), (2.5, 2), (5, 5), (60, 5)])
def test_tokens_after_elapsed(limiter, clock, elapsed, allowed):
    drain(limiter, "k")
    clock.advance(elapsed)
    assert drain(limiter, "k") == allowed


def test_refill_accumulates_across_calls(limiter, clock):
    drain(limiter, "k")
    for _ in range(4):
        clock.advance(0.25)
        limiter.allow("other")
    assert limiter.allow("k")
    assert not limiter.allow("k")


def test_large_clock_values(make_limiter, clock):
    clock.now = 1.7e9
    lim = make_limiter(rate=1.0, burst=2)
    drain(lim, "k")
    clock.advance(1)
    assert lim.allow("k")


# --- keys ------------------------------------------------------------------------


def test_keys_are_independent(limiter):
    drain(limiter, "a")
    assert drain(limiter, "b") == 5


def test_each_key_is_tracked(limiter):
    for key in ("a", "b", "c"):
        limiter.allow(key)
    assert len(limiter) == 3


def test_reset_restores_a_full_bucket(limiter):
    drain(limiter, "k")
    limiter.reset("k")
    assert drain(limiter, "k") == 5


def test_reset_only_affects_that_key(limiter):
    drain(limiter, "a")
    drain(limiter, "b")
    limiter.reset("a")
    assert limiter.allow("a")
    assert not limiter.allow("b")


def test_reset_stops_tracking_the_key(limiter):
    limiter.allow("a")
    limiter.allow("b")
    limiter.reset("a")
    assert len(limiter) == 1


# --- peek ------------------------------------------------------------------------


def test_peek_new_key_is_full(limiter):
    assert limiter.peek("k") == 5


def test_peek_does_not_consume(limiter):
    for _ in range(10):
        limiter.peek("k")
    assert drain(limiter, "k") == 5


def test_peek_after_spending(limiter):
    limiter.acquire("k", 2)
    assert limiter.peek("k") == 3


def test_peek_sees_refill(limiter, clock):
    drain(limiter, "k")
    clock.advance(3)
    assert limiter.peek("k") == 3


# --- memory bound ---------------------------------------------------------------


def test_never_tracks_more_than_max_keys(make_limiter):
    lim = make_limiter(max_keys=3)
    for i in range(10):
        lim.allow(f"k{i}")
    assert len(lim) == 3


def test_dropped_key_starts_full(make_limiter):
    lim = make_limiter(burst=2, max_keys=2)
    drain(lim, "a")
    lim.allow("b")
    lim.allow("c")
    assert drain(lim, "a") == 2


def test_newest_key_is_kept(make_limiter):
    lim = make_limiter(burst=2, max_keys=2)
    lim.allow("a")
    lim.allow("b")
    drain(lim, "c")
    assert not lim.allow("c")


# --- decisions --------------------------------------------------------------------


def test_decision_is_immutable(limiter):
    d = limiter.acquire("k")
    with pytest.raises(dataclasses.FrozenInstanceError):
        d.allowed = False


def test_decision_compares_by_value():
    assert Decision(True, 3, 0.0) == Decision(True, 3, 0.0)


def test_bucket_holds_float_tokens(limiter):
    limiter.acquire("k", 2)
    assert limiter._buckets["k"].tokens == 3.0
