# Ledgerlite

A small double-entry ledger: accounts, transfers between them, balances, and idempotent retries.
SQLite underneath, a thin JSON API on top. No HTTP server: `Api.handle(method, path, body, headers)`
is what the HTTP layer (not in this repository) calls.

## Model

- An **account** has a name and a balance. The balance is not stored: it is the sum of the account's
  entries.
- A **transfer** moves an amount from one account to another. It writes one transfer row and two
  entries: minus the amount on the source, plus the amount on the destination. The entries of every
  transfer sum to zero, so the entries of the whole ledger do too.
- A **deposit** is a transfer from `@external`, the account that stands for the world outside the
  ledger. It may go negative; no other account may unless it was opened with `allow_overdraft`.
- Amounts are integers in the currency's minor unit in the database (cents for USD) and decimal
  strings (`"12.34"`) in the API. Never floats.
- Every account has a currency (USD, EUR, GBP, CHF or JPY). Transfers between accounts in different
  currencies convert at the current exchange rate. See `docs/multi-currency.md`.

## Idempotency

`POST /transfers` and `POST /accounts/{id}/deposits` take an `Idempotency-Key` header. A retry with
the same key and the same request returns the original transfer (200 instead of 201) and moves no
money. The same key with a different request is a 409: the client has a bug, and guessing which
request it meant would be worse.

## Layout

| | |
|---|---|
| `ledgerlite/db.py` | the connection, transactions, numbered migrations |
| `ledgerlite/migrations/` | `NNN_name.sql`, applied in order, each once |
| `ledgerlite/money.py` | parsing, printing and converting amounts |
| `ledgerlite/fx.py` | exchange rates and their cache |
| `ledgerlite/service.py` | the ledger: every rule about money lives here |
| `ledgerlite/api.py` | routes, request validation, JSON in and out |
| `ledgerlite/app.py` | wires them together |

## Deploying

Migrations run at start-up (`create_app`). We deploy by running the new version's migrations first,
then rolling the new code out instance by instance, so for a few minutes the previous version runs
against the new schema. Every migration must keep the previous version working.
