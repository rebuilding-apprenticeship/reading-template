"""Subscriptions: who is on which plan, and for which period. In production this is a table;
here it is a dictionary with the same operations."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date


@dataclass
class Subscription:
    customer: str
    plan: str
    period_start: date
    period_end: date  # exclusive: the first day of the next period
    history: list[str] = field(default_factory=list)


class NoSubscription(Exception):
    pass


class Subscriptions:
    def __init__(self) -> None:
        self._subs: dict[str, Subscription] = {}

    def add(self, sub: Subscription) -> None:
        self._subs[sub.customer] = sub

    def get(self, customer: str) -> Subscription:
        try:
            return self._subs[customer]
        except KeyError:
            raise NoSubscription(f"{customer} has no subscription") from None

    def save(self, sub: Subscription) -> None:
        self._subs[sub.customer] = sub
