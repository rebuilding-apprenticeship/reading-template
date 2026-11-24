# planswitch: switch plan anytime

The code behind the Billing page's new "Switch plan" button. Read `../SYSTEM.md` first: it explains plans, billing periods, the payment provider and the jobs that run on their own.

| File | What it is |
|---|---|
| `planswitch/switch.ts` | the switch itself: works out the amounts, charges, changes the plan, refunds |
| `planswitch/proration.ts` | how much of a period is left, and what that part costs |
| `planswitch/catalog.ts` | the plans and their prices |
| `planswitch/payments.ts` | a fake of the payment provider: records charges and refunds, and can be told to fail |
| `planswitch/subscriptions.ts` | who is on which plan, for which period |
| `tryswitch.ts` | runs one switch from a JSON scenario and prints the money movements |
| `tests/switch.test.ts` | the feature's tests (green) |

## Running it

`python run.py run RDG-10` runs the tests. `python run.py run RDG-10 scenarios/monthly-upgrade.json` runs one switch and prints what the customer was charged and refunded, in cents (the path is relative to this folder). Directly:

```
node --experimental-strip-types tryswitch.ts scenarios/monthly-upgrade.json
```

A scenario is a small JSON file: the customer's plan and period, the plan they switch to, the day they switch, and whether the provider's refunds fail (`"refund_fails": true`) or its charges do (`"charge_fails": true`). Copy one from `scenarios/` and change it to try a case of your own.
