"""The payment provider, as the switch sees it. The real client talks to the provider's API;
this one keeps a list of what happened, and can be told to fail, for local runs and tests."""

from __future__ import annotations

import itertools
from dataclasses import dataclass, field


class PaymentError(Exception):
    """The provider refused the request or didn't answer in time."""


@dataclass
class Movement:
    id: str
    customer: str
    kind: str  # "charge" or "refund"
    amount: int  # cents, always positive
    reason: str


@dataclass
class FakePayments:
    fail_charges: bool = False
    fail_refunds: bool = False
    movements: list[Movement] = field(default_factory=list)
    _ids: itertools.count = field(default_factory=lambda: itertools.count(1))

    def charge(self, customer: str, amount: int, reason: str) -> Movement:
        if self.fail_charges:
            raise PaymentError("card declined")
        return self._record(customer, "charge", amount, reason)

    def refund(self, customer: str, amount: int, reason: str) -> Movement:
        if self.fail_refunds:
            raise PaymentError("timed out waiting for the provider")
        return self._record(customer, "refund", amount, reason)

    def _record(self, customer: str, kind: str, amount: int, reason: str) -> Movement:
        m = Movement(f"pm_{next(self._ids)}", customer, kind, amount, reason)
        self.movements.append(m)
        return m

    def net(self, customer: str) -> int:
        """What the customer has paid in total: charges minus refunds."""
        return sum(m.amount if m.kind == "charge" else -m.amount for m in self.movements if m.customer == customer)
