# planswitch: switch plan anytime

The code behind the Billing page's new "Switch plan" button. Read `../SYSTEM.md` first: it explains plans, billing periods, the payment provider and the jobs that run on their own.

| File | What it is |
|---|---|
| `planswitch/switch.py` | the switch itself: works out the amounts, charges, changes the plan, refunds |
| `planswitch/proration.py` | how much of a period is left, and what that part costs |
| `planswitch/catalog.py` | the plans and their prices |
| `planswitch/payments.py` | a fake of the payment provider: records charges and refunds, and can be told to fail |
| `planswitch/subscriptions.py` | who is on which plan, for which period |
| `try_switch.py` | runs one switch from a JSON scenario and prints the money movements |
| `tests/test_switch.py` | the feature's tests (green) |

## Running it

`python run.py run RDG-10` runs the tests. `python run.py run RDG-10 scenarios/monthly-upgrade.json` runs one switch and prints what the customer was charged and refunded, in cents (the path is relative to this folder). Directly:

```
python3 try_switch.py scenarios/monthly-upgrade.json
```

A scenario is a small JSON file: the customer's plan and period, the plan they switch to, the day they switch, and whether the provider's refunds fail (`"refund_fails": true`) or its charges do (`"charge_fails": true`). Copy one from `scenarios/` and change it to try a case of your own.
