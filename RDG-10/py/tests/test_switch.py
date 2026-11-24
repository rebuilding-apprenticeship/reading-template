"""Tests for switch plan anytime. These ran green in CI for the beta."""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from planswitch.payments import FakePayments  # noqa: E402
from planswitch.proration import prorate  # noqa: E402
from planswitch.subscriptions import Subscription, Subscriptions  # noqa: E402
from planswitch.switch import SamePlan, switch_plan  # noqa: E402
from planswitch.payments import PaymentError  # noqa: E402


@pytest.fixture
def world():
    subs = Subscriptions()
    subs.add(Subscription("acme", "team-m", date(2026, 6, 1), date(2026, 7, 1)))
    return subs, FakePayments()


def test_prorate_half_a_month():
    assert prorate(3_000, 15) == 1_500


def test_prorate_nothing_left():
    assert prorate(3_000, 0) == 0


def test_upgrade_charges_new_plan_and_refunds_old(world):
    subs, pay = world
    r = switch_plan(subs, pay, "acme", "business-m", date(2026, 6, 16))
    assert r.days_left == 15
    assert r.charged == 6_450
    assert r.refunded == 2_450
    assert pay.net("acme") == 4_000
    assert subs.get("acme").plan == "business-m"


def test_downgrade_customer_gets_money_back(world):
    subs, pay = world
    switch_plan(subs, pay, "acme", "starter-m", date(2026, 6, 16))
    assert pay.net("acme") == 950 - 2_450


def test_same_plan_is_refused(world):
    subs, pay = world
    with pytest.raises(SamePlan):
        switch_plan(subs, pay, "acme", "team-m", date(2026, 6, 16))
    assert pay.movements == []


def test_declined_card_changes_nothing(world):
    subs, pay = world
    pay.fail_charges = True
    with pytest.raises(PaymentError):
        switch_plan(subs, pay, "acme", "business-m", date(2026, 6, 16))
    assert subs.get("acme").plan == "team-m"


def test_refund_failure_does_not_block_the_switch(world):
    subs, pay = world
    pay.fail_refunds = True
    r = switch_plan(subs, pay, "acme", "business-m", date(2026, 6, 16))
    assert r.refund_failed
    assert subs.get("acme").plan == "business-m"
