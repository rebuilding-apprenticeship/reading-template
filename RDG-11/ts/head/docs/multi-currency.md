# Multi-currency

Ledgerlite accounts can hold USD, EUR, GBP, CHF or JPY. This page says how amounts, rates,
conversion and idempotency work once more than one currency is involved.

## Accounts and amounts

- Every account has one currency, chosen when it is opened (`"currency": "EUR"`). It can't change.
  Accounts opened before this release are USD.
- Amounts are stored as integers in the currency's minor unit: cents for USD, EUR and CHF, pence
  for GBP, whole yen for JPY. The API still takes and returns decimal strings: `"12.34"`, `"1500"`.
- An amount with more decimal places than its currency has is rejected (`"10.5"` JPY is a 400).
- A balance is always in the account's currency.

## Transfers between currencies

`POST /transfers` takes an optional `currency`: the currency of `amount`. It must be the source
account's currency (the default) or the destination's. The other side is converted at the current
rate. For example, `{"from": 1, "to": 2, "amount": "10.00", "currency": "EUR"}` from a USD account
to a EUR account credits exactly 10.00 EUR and debits whatever that costs in USD.

Every cross-currency transfer records the rate it used in `transfers.fx_rate`, and statements show
it next to each entry, so a customer can see how an amount was converted.

The overdraft rule is unchanged: the source account must have enough to cover the debit, in its own
currency.

## Rates

Rates live in the `fx_rates` table, one row per pair, written by the nightly import or by
`PUT /fx/rates/{base}/{quote}` with `{"rate": "0.92"}`. A rate is the number of units of `quote`
one unit of `base` buys. If only one direction of a pair is in the table, the other is derived as
its inverse, using exact decimal arithmetic.

Rates are cached in memory for five minutes (`FX_CACHE_TTL_SECONDS`), then read from the table
again, so a new rate is in use within five minutes everywhere.

## Rounding

Conversions round half to even (banker's rounding) to the minor unit of the target currency, so
rounding errors don't drift in one direction. `GET /fx/quote?from=EUR&to=USD&amount=10.00` uses the
same conversion, so a quote always matches what a transfer made at the same rate books.

## Idempotency

As before: retrying with the same `Idempotency-Key` and the same request returns the original
transfer (200) and moves no money. The same key with a different request (another account,
amount or currency) is a 409.

## Deploying

The migration (`002_multi_currency.sql`) only adds things and gives every new column a default, so
it is safe to run while the previous version is still serving traffic, as our deploys do.
