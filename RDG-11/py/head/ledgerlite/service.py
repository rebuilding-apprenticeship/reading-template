"""The ledger. Every rule about money lives here; the API only translates."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timezone
from decimal import Decimal

from .db import Database
from .errors import Conflict, InsufficientFunds, NotFound, ValidationError
from .fx import RateProvider
from .money import DEFAULT_CURRENCY, Money, convert, display, exponent, format_minor, parse_amount

EXTERNAL = "@external"


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Ledger:
    def __init__(self, db: Database, rates: RateProvider, clock: Callable[[], str] = utc_now) -> None:
        self.db = db
        self.rates = rates
        self.clock = clock

    # --- accounts ---------------------------------------------------------------------------------

    def open_account(self, name: str, allow_overdraft: bool = False, currency: str = DEFAULT_CURRENCY) -> dict:
        name = name.strip()
        if not name or name.startswith("@"):
            raise ValidationError("account names can't be empty or start with @")
        exponent(currency)  # raises UnsupportedCurrency
        with self.db.transaction():
            if self.db.one("SELECT 1 FROM accounts WHERE name = ?", (name,)):
                raise Conflict(f"there is already an account called {name!r}")
            account_id = self.db.execute(
                "INSERT INTO accounts (name, allow_overdraft, currency, created_at) VALUES (?, ?, ?, ?)",
                (name, int(allow_overdraft), currency, self.clock()),
            ).lastrowid
        return self.get_account(account_id)

    def get_account(self, account_id: int) -> dict:
        row = self.db.one("SELECT * FROM accounts WHERE id = ?", (account_id,))
        if row is None:
            raise NotFound(f"no account {account_id}")
        balance = self.balance(account_id)
        return {
            "id": row["id"], "name": row["name"], "currency": row["currency"],
            "balance_minor": balance, "balance": format_minor(balance, row["currency"]),
            "allow_overdraft": bool(row["allow_overdraft"]), "closed": row["closed_at"] is not None,
        }

    def balance(self, account_id: int) -> int:
        """In the account's currency, minor units. Every entry on an account is in its currency."""
        return self.db.one("SELECT COALESCE(SUM(amount_minor), 0) FROM entries WHERE account_id = ?", (account_id,))[0]

    def close_account(self, account_id: int) -> dict:
        with self.db.transaction():
            account = self._open_account(account_id)
            if self.balance(account_id) != 0:
                raise Conflict(f"account {account['name']} still has a balance; move it out first")
            self.db.execute("UPDATE accounts SET closed_at = ? WHERE id = ?", (self.clock(), account_id))
        return self.get_account(account_id)

    def _open_account(self, account_id: int):
        row = self.db.one("SELECT * FROM accounts WHERE id = ?", (account_id,))
        if row is None:
            raise NotFound(f"no account {account_id}")
        if row["closed_at"] is not None:
            raise Conflict(f"account {row['name']} is closed")
        return row

    def _external(self, currency: str) -> int:
        """The outside world, one account per currency (@external for USD, as before)."""
        name = EXTERNAL if currency == DEFAULT_CURRENCY else f"{EXTERNAL}:{currency}"
        row = self.db.one("SELECT id FROM accounts WHERE name = ?", (name,))
        if row is not None:
            return row["id"]
        return self.db.execute(
            "INSERT INTO accounts (name, allow_overdraft, currency, created_at) VALUES (?, 1, ?, ?)",
            (name, currency, self.clock()),
        ).lastrowid

    def currency_of(self, account_id: int) -> str:
        row = self.db.one("SELECT currency FROM accounts WHERE id = ?", (account_id,))
        if row is None:
            raise NotFound(f"no account {account_id}")
        return row["currency"]

    # --- transfers --------------------------------------------------------------------------------

    def deposit(self, account_id: int, amount_minor: int, idempotency_key: str | None = None) -> tuple[dict, bool]:
        with self.db.transaction():
            currency = self.currency_of(account_id)
            return self.transfer(self._external(currency), account_id, amount_minor, currency,
                                 idempotency_key, memo="deposit")

    def transfer(self, from_id: int, to_id: int, amount_minor: int, currency: str | None = None,
                 idempotency_key: str | None = None, memo: str = "") -> tuple[dict, bool]:
        """Move an amount from one account to another. Returns (transfer, created).

        `currency` is the currency the amount is in: the source account's (the default) or the
        destination's. If the accounts' currencies differ, the other side is converted at the current
        rate. A retry with the same idempotency key and the same request returns the original
        transfer and created=False."""
        if amount_minor <= 0:
            raise ValidationError("amount must be greater than zero")
        if from_id == to_id:
            raise ValidationError("can't transfer from an account to itself")
        with self.db.transaction():
            if idempotency_key is not None:
                prior = self.db.one("SELECT * FROM transfers WHERE idempotency_key = ?", (idempotency_key,))
                if prior is not None:
                    if (prior["from_account"], prior["to_account"], prior["amount_minor"]) != (from_id, to_id, amount_minor):
                        raise Conflict("this idempotency key was used for a different request")
                    return self._transfer(prior), False
            source = self._open_account(from_id)
            target = self._open_account(to_id)
            currency = currency or source["currency"]
            if currency not in (source["currency"], target["currency"]):
                raise ValidationError(f"amount must be in {source['currency']} or {target['currency']}")
            amount = Money(amount_minor, currency)
            debit = convert(amount, source["currency"], self.rates.rate(currency, source["currency"]))
            credit = convert(amount, target["currency"], self.rates.rate(currency, target["currency"]))
            if not source["allow_overdraft"] and self.balance(from_id) < amount.minor:
                raise InsufficientFunds(
                    f"account {source['name']} has {format_minor(self.balance(from_id), source['currency'])}")
            transfer_id = self.db.execute(
                "INSERT INTO transfers (from_account, to_account, amount_minor, currency, memo, idempotency_key,"
                " created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (from_id, to_id, amount.minor, currency, memo, idempotency_key, self.clock()),
            ).lastrowid
            self._entry(transfer_id, from_id, Money(-debit.minor, debit.currency))
            self._entry(transfer_id, to_id, credit)
        return self.get_transfer(transfer_id), True

    def _entry(self, transfer_id: int, account_id: int, amount: Money) -> None:
        self.db.execute("INSERT INTO entries (transfer_id, account_id, amount_minor, currency) VALUES (?, ?, ?, ?)",
                        (transfer_id, account_id, amount.minor, amount.currency))

    def quote(self, source: str, target: str, amount_text: str) -> dict:
        """What `amount_text` in `source` would be in `target` at the current rate. Changes nothing."""
        minor = parse_amount(amount_text, source)
        rate = self.rates.rate(source, target)
        converted = Decimal(minor).scaleb(-exponent(source)) * rate
        return {"from": source, "to": target, "amount": amount_text.strip(),
                "converted": display(converted, target), "rate": str(rate)}

    def get_transfer(self, transfer_id: int) -> dict:
        row = self.db.one("SELECT * FROM transfers WHERE id = ?", (transfer_id,))
        if row is None:
            raise NotFound(f"no transfer {transfer_id}")
        return self._transfer(row)

    def _transfer(self, row) -> dict:
        return {
            "id": row["id"], "from": row["from_account"], "to": row["to_account"],
            "amount_minor": row["amount_minor"], "currency": row["currency"],
            "amount": format_minor(row["amount_minor"], row["currency"]),
            "fx_rate": row["fx_rate"], "memo": row["memo"], "created_at": row["created_at"],
        }

    def statement(self, account_id: int, limit: int = 50) -> list[dict]:
        """The account's entries, newest first, each with the transfer it belongs to."""
        self.get_account(account_id)
        rows = self.db.all(
            "SELECT e.id, e.amount_minor, e.currency, t.id AS transfer_id, t.memo, t.fx_rate, t.created_at,"
            " CASE WHEN e.amount_minor < 0 THEN t.to_account ELSE t.from_account END AS counterparty"
            " FROM entries e JOIN transfers t ON t.id = e.transfer_id"
            " WHERE e.account_id = ? ORDER BY e.id DESC LIMIT ?",
            (account_id, limit),
        )
        return [
            {"entry": r["id"], "transfer": r["transfer_id"], "amount": format_minor(r["amount_minor"], r["currency"]),
             "currency": r["currency"], "counterparty": r["counterparty"], "memo": r["memo"],
             "fx_rate": r["fx_rate"], "at": r["created_at"]}
            for r in rows
        ]
