"""The plans customers can be on. Prices are in cents, per billing period."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Plan:
    code: str
    name: str
    price: int  # cents per billing period
    period: str  # "monthly" or "annual"


PLANS: dict[str, Plan] = {
    p.code: p
    for p in (
        Plan("starter-m", "Starter (monthly)", 1_900, "monthly"),
        Plan("team-m", "Team (monthly)", 4_900, "monthly"),
        Plan("business-m", "Business (monthly)", 12_900, "monthly"),
        Plan("starter-y", "Starter (annual)", 19_000, "annual"),
        Plan("team-y", "Team (annual)", 49_000, "annual"),
        Plan("business-y", "Business (annual)", 129_000, "annual"),
    )
}


class UnknownPlan(Exception):
    pass


def plan(code: str) -> Plan:
    try:
        return PLANS[code]
    except KeyError:
        raise UnknownPlan(f"no plan called {code!r}") from None
