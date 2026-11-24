"""The ledger. Every rule about money lives here; the API only translates."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timezone

from .db import Database
from .errors import Conflict, InsufficientFunds, NotFound, ValidationError
from .money import format_cents

EXTERNAL = "@external"


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Ledger:
    def __init__(self, db: Database, clock: Callable[[], str] = utc_now) -> None:
        self.db = db
        self.clock = clock

    # --- accounts ---------------------------------------------------------------------------------

    def open_account(self, name: str, allow_overdraft: bool = False) -> dict:
        name = name.strip()
        if not name or name.startswith("@"):
            raise ValidationError("account names can't be empty or start with @")
        with self.db.transaction():
            if self.db.one("SELECT 1 FROM accounts WHERE name = ?", (name,)):
                raise Conflict(f"there is already an account called {name!r}")
            account_id = self.db.execute(
                "INSERT INTO accounts (name, allow_overdraft, created_at) VALUES (?, ?, ?)",
                (name, int(allow_overdraft), self.clock()),
            ).lastrowid
        return self.get_account(account_id)

    def get_account(self, account_id: int) -> dict:
        row = self.db.one("SELECT * FROM accounts WHERE id = ?", (account_id,))
        if row is None:
            raise NotFound(f"no account {account_id}")
        balance = self.balance(account_id)
        return {
            "id": row["id"], "name": row["name"], "balance_cents": balance, "balance": format_cents(balance),
            "allow_overdraft": bool(row["allow_overdraft"]), "closed": row["closed_at"] is not None,
        }

    def balance(self, account_id: int) -> int:
        return self.db.one("SELECT COALESCE(SUM(amount_cents), 0) FROM entries WHERE account_id = ?", (account_id,))[0]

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

    def _external(self) -> int:
        row = self.db.one("SELECT id FROM accounts WHERE name = ?", (EXTERNAL,))
        if row is not None:
            return row["id"]
        return self.db.execute(
            "INSERT INTO accounts (name, allow_overdraft, created_at) VALUES (?, 1, ?)", (EXTERNAL, self.clock())
        ).lastrowid

    # --- transfers --------------------------------------------------------------------------------

    def deposit(self, account_id: int, amount_cents: int, idempotency_key: str | None = None) -> tuple[dict, bool]:
        with self.db.transaction():
            return self.transfer(self._external(), account_id, amount_cents, idempotency_key, memo="deposit")

    def transfer(self, from_id: int, to_id: int, amount_cents: int,
                 idempotency_key: str | None = None, memo: str = "") -> tuple[dict, bool]:
        """Move amount_cents from one account to another. Returns (transfer, created). A retry with the
        same idempotency key and the same request returns the original transfer and created=False."""
        if amount_cents <= 0:
            raise ValidationError("amount must be greater than zero")
        if from_id == to_id:
            raise ValidationError("can't transfer from an account to itself")
        with self.db.transaction():
            if idempotency_key is not None:
                prior = self.db.one("SELECT * FROM transfers WHERE idempotency_key = ?", (idempotency_key,))
                if prior is not None:
                    if (prior["from_account"], prior["to_account"], prior["amount_cents"]) != (from_id, to_id, amount_cents):
                        raise Conflict("this idempotency key was used for a different request")
                    return self._transfer(prior), False
            source = self._open_account(from_id)
            self._open_account(to_id)
            if not source["allow_overdraft"] and self.balance(from_id) < amount_cents:
                raise InsufficientFunds(f"account {source['name']} has {format_cents(self.balance(from_id))}")
            transfer_id = self.db.execute(
                "INSERT INTO transfers (from_account, to_account, amount_cents, memo, idempotency_key, created_at)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                (from_id, to_id, amount_cents, memo, idempotency_key, self.clock()),
            ).lastrowid
            self.db.execute("INSERT INTO entries (transfer_id, account_id, amount_cents) VALUES (?, ?, ?)",
                            (transfer_id, from_id, -amount_cents))
            self.db.execute("INSERT INTO entries (transfer_id, account_id, amount_cents) VALUES (?, ?, ?)",
                            (transfer_id, to_id, amount_cents))
        return self.get_transfer(transfer_id), True

    def get_transfer(self, transfer_id: int) -> dict:
        row = self.db.one("SELECT * FROM transfers WHERE id = ?", (transfer_id,))
        if row is None:
            raise NotFound(f"no transfer {transfer_id}")
        return self._transfer(row)

    def _transfer(self, row) -> dict:
        return {
            "id": row["id"], "from": row["from_account"], "to": row["to_account"],
            "amount_cents": row["amount_cents"], "amount": format_cents(row["amount_cents"]),
            "memo": row["memo"], "created_at": row["created_at"],
        }

    def statement(self, account_id: int, limit: int = 50) -> list[dict]:
        """The account's entries, newest first, each with the transfer it belongs to."""
        self.get_account(account_id)
        rows = self.db.all(
            "SELECT e.id, e.amount_cents, t.id AS transfer_id, t.memo, t.created_at,"
            " CASE WHEN e.amount_cents < 0 THEN t.to_account ELSE t.from_account END AS counterparty"
            " FROM entries e JOIN transfers t ON t.id = e.transfer_id"
            " WHERE e.account_id = ? ORDER BY e.id DESC LIMIT ?",
            (account_id, limit),
        )
        return [
            {"entry": r["id"], "transfer": r["transfer_id"], "amount": format_cents(r["amount_cents"]),
             "counterparty": r["counterparty"], "memo": r["memo"], "at": r["created_at"]}
            for r in rows
        ]
