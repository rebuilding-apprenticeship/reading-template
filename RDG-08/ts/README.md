# billing_calc (TypeScript)

The pricing engine behind the monthly invoice run. It has been in production since 2016 and has had many owners. Nobody wrote tests for it. It works, as far as anyone knows, and finance would like it to stay that way.

| File | What it does |
|---|---|
| `billing_calc.ts` | the engine: one invoice (`calc`) and an invoice run (`run`). **This is what you read.** |
| `legacy_rates.ts` | the price, tax and coupon tables. **Read this too.** |
| `run.ts` | the runner: one JSON input in, JSON out. Not part of the legacy code |
| `characterise.ts` | the characterisation harness: records and checks `RDG-08/cases.json`. Not part of the legacy code |

## Running it

`python run.py run RDG-08 examples/team-monthly.json` prints the invoice for one input. Paths are taken from the repo root or from `RDG-08/`. Write your own inputs anywhere (a `scratch/` folder is fine).

An input is one invoice, a JSON object, or an **invoice run**, a JSON list of invoices calculated in order in one run. The output is the invoice (or the list). An invoice the code rejects comes out as `{"error": "..."}`. All amounts are integers.

What the old wiki says about the input fields (it may be out of date):

| Field | Meaning |
|---|---|
| `plan` | the plan name |
| `seats` | number of users (default 1) |
| `api` | API calls this month |
| `gb` | storage used |
| `region` | two-letter country code (default US) |
| `vat` | the customer's VAT id, if they gave one |
| `cycle` | `m` monthly (default) or `y` annual |
| `days` | for a first invoice that doesn't cover the whole month |
| `coupon` | a coupon code |
| `tenure` | how long they've been a customer |
| `addons` | a list of add-ons |
| `campaign` | the marketing campaign the signup came from |
| `cust` | the customer id, copied to the invoice |

## Characterisation tests

A characterisation test pins down what code does today, before anyone decides what it should do. You write the inputs; the harness records the outputs.

1. Add cases to `RDG-08/cases.json`: `{"name": "...", "input": {...}, "expected": null}`. The input can be a list (an invoice run).
2. `python run.py run RDG-08 record` fills in `expected` for every case where it's `null`, from what the code does now. It leaves recorded cases alone. To re-record one, set its `expected` back to `null`.
3. Read what was recorded. It is what the code does, not what it should do.
4. `python run.py run RDG-08 check` runs every case and shows each difference, field by field. On the code as shipped, all should pass.

Each case runs in a fresh invoice run, so the order of cases doesn't matter. The order of invoices inside one case does.

Directly, from `RDG-08/ts/`: `node --experimental-strip-types run.ts ../examples/team-monthly.json`, and `characterise.ts record|check [cases.json]`.
