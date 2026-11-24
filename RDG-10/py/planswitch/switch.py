"""Switch plan anytime: move a customer to another plan in the middle of a billing period.

The customer pays for the rest of the period on the new plan, and gets back what they hadn't
used of the old one. The period itself doesn't change.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date

from .catalog import plan
from .payments import PaymentError
from .proration import days_left, prorate
from .subscriptions import Subscriptions

log = logging.getLogger("planswitch")


class SamePlan(Exception):
    pass


@dataclass
class SwitchResult:
    customer: str
    old_plan: str
    new_plan: str
    days_left: int
    charged: int  # cents
    refunded: int  # cents
    refund_failed: bool


def switch_plan(subs: Subscriptions, payments, customer: str, new_plan: str, today: date) -> SwitchResult:
    sub = subs.get(customer)
    if sub.plan == new_plan:
        raise SamePlan(f"{customer} is already on {new_plan}")
    old, new = plan(sub.plan), plan(new_plan)

    days = days_left(sub.period_end, today)
    unused = prorate(old.price, days)
    cost = prorate(new.price, days)

    # Charge for the new plan first, so nobody gets the better plan without paying for it.
    # If the card is declined we stop here and nothing has changed.
    payments.charge(customer, cost, f"switch to {new.code}: {days} days")

    sub.plan = new.code
    sub.history.append(f"{today.isoformat()} {old.code} -> {new.code}")
    subs.save(sub)

    refunded, refund_failed = 0, False
    if unused > 0:
        try:
            payments.refund(customer, unused, f"unused {old.code}: {days} days")
            refunded = unused
        except PaymentError as e:
            # Safe to carry on: the nightly reconciliation job picks up failed refunds and retries them.
            log.warning("refund of %d for %s failed: %s", unused, customer, e)
            refund_failed = True

    log.info("switched %s from %s to %s: charged %d, refunded %d", customer, old.code, new.code, cost, refunded)
    return SwitchResult(customer, old.code, new.code, days, cost, refunded, refund_failed)
