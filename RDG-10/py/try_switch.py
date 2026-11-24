"""Run one plan switch from a JSON scenario and print what the customer was charged and refunded.

    python3 try_switch.py scenarios/monthly-upgrade.json

A scenario: {"customer": "acme", "plan": "team-m", "period_start": "2026-03-01",
"period_end": "2026-04-01", "switch_to": "business-m", "today": "2026-03-11",
"refund_fails": false}. Amounts in the output are cents.
"""

from __future__ import annotations

import json
import logging
import sys
from dataclasses import asdict
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from planswitch.payments import FakePayments  # noqa: E402
from planswitch.subscriptions import Subscription, Subscriptions  # noqa: E402
from planswitch.switch import switch_plan  # noqa: E402


def main(path: str) -> int:
    s = json.loads(Path(path).read_text(encoding="utf-8"))
    subs = Subscriptions()
    subs.add(Subscription(s["customer"], s["plan"], date.fromisoformat(s["period_start"]), date.fromisoformat(s["period_end"])))
    payments = FakePayments(fail_refunds=bool(s.get("refund_fails")), fail_charges=bool(s.get("charge_fails")))
    out: dict = {"scenario": s}
    try:
        out["result"] = asdict(switch_plan(subs, payments, s["customer"], s["switch_to"], date.fromisoformat(s["today"])))
    except Exception as e:  # show the error as data, like the API would
        out["error"] = f"{type(e).__name__}: {e}"
    out["movements"] = [asdict(m) for m in payments.movements]
    out["net_paid"] = payments.net(s["customer"])
    out["plan_now"] = subs.get(s["customer"]).plan
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s", stream=sys.stderr)
    if len(sys.argv) != 2:
        print(__doc__, file=sys.stderr)
        sys.exit(2)
    sys.exit(main(sys.argv[1]))
