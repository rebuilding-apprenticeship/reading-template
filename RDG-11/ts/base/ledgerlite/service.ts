// The ledger. Every rule about money lives here; the API only translates.
import type { Database, Row } from "./db.ts";
import { Conflict, InsufficientFunds, NotFound, ValidationError } from "./errors.ts";
import { formatCents } from "./money.ts";

export const EXTERNAL = "@external";

export type Clock = () => string;
export const utcNow: Clock = () => new Date().toISOString().replace(/\.\d+Z$/, "Z");

export interface Account {
  id: number; name: string; balance_cents: number; balance: string; allow_overdraft: boolean; closed: boolean;
}
export interface Transfer {
  id: number; from: number; to: number; amount_cents: number; amount: string; memo: string; created_at: string;
}

export class Ledger {
  readonly db: Database;
  readonly clock: Clock;

  constructor(db: Database, clock: Clock = utcNow) {
    this.db = db;
    this.clock = clock;
  }

  // --- accounts ---------------------------------------------------------------------------------

  openAccount(name: string, allowOverdraft = false): Account {
    name = name.trim();
    if (!name || name.startsWith("@")) throw new ValidationError("account names can't be empty or start with @");
    const id = this.db.transaction(() => {
      if (this.db.one("SELECT 1 FROM accounts WHERE name = ?", [name])) {
        throw new Conflict(`there is already an account called '${name}'`);
      }
      return this.db.execute("INSERT INTO accounts (name, allow_overdraft, created_at) VALUES (?, ?, ?)",
        [name, allowOverdraft ? 1 : 0, this.clock()]);
    });
    return this.getAccount(id);
  }

  getAccount(accountId: number): Account {
    const row = this.db.one("SELECT * FROM accounts WHERE id = ?", [accountId]);
    if (!row) throw new NotFound(`no account ${accountId}`);
    const balance = this.balance(accountId);
    return {
      id: Number(row.id), name: String(row.name), balance_cents: balance, balance: formatCents(balance),
      allow_overdraft: Boolean(row.allow_overdraft), closed: row.closed_at !== null,
    };
  }

  balance(accountId: number): number {
    return Number(this.db.one("SELECT COALESCE(SUM(amount_cents), 0) AS b FROM entries WHERE account_id = ?", [accountId])!.b);
  }

  closeAccount(accountId: number): Account {
    this.db.transaction(() => {
      const account = this.openRow(accountId);
      if (this.balance(accountId) !== 0) {
        throw new Conflict(`account ${account.name} still has a balance; move it out first`);
      }
      this.db.execute("UPDATE accounts SET closed_at = ? WHERE id = ?", [this.clock(), accountId]);
    });
    return this.getAccount(accountId);
  }

  private openRow(accountId: number): Row {
    const row = this.db.one("SELECT * FROM accounts WHERE id = ?", [accountId]);
    if (!row) throw new NotFound(`no account ${accountId}`);
    if (row.closed_at !== null) throw new Conflict(`account ${row.name} is closed`);
    return row;
  }

  private external(): number {
    const row = this.db.one("SELECT id FROM accounts WHERE name = ?", [EXTERNAL]);
    if (row) return Number(row.id);
    return this.db.execute("INSERT INTO accounts (name, allow_overdraft, created_at) VALUES (?, 1, ?)", [EXTERNAL, this.clock()]);
  }

  // --- transfers --------------------------------------------------------------------------------

  deposit(accountId: number, amountCents: number, idempotencyKey: string | null = null): [Transfer, boolean] {
    return this.db.transaction(() => this.transfer(this.external(), accountId, amountCents, idempotencyKey, "deposit"));
  }

  /** Move amountCents from one account to another. Returns [transfer, created]. A retry with the
   *  same idempotency key and the same request returns the original transfer and created=false. */
  transfer(fromId: number, toId: number, amountCents: number, idempotencyKey: string | null = null, memo = ""): [Transfer, boolean] {
    if (amountCents <= 0) throw new ValidationError("amount must be greater than zero");
    if (fromId === toId) throw new ValidationError("can't transfer from an account to itself");
    const result = this.db.transaction((): [number, boolean] => {
      if (idempotencyKey !== null) {
        const prior = this.db.one("SELECT * FROM transfers WHERE idempotency_key = ?", [idempotencyKey]);
        if (prior) {
          if (Number(prior.from_account) !== fromId || Number(prior.to_account) !== toId || Number(prior.amount_cents) !== amountCents) {
            throw new Conflict("this idempotency key was used for a different request");
          }
          return [Number(prior.id), false];
        }
      }
      const source = this.openRow(fromId);
      this.openRow(toId);
      if (!source.allow_overdraft && this.balance(fromId) < amountCents) {
        throw new InsufficientFunds(`account ${source.name} has ${formatCents(this.balance(fromId))}`);
      }
      const transferId = this.db.execute(
        "INSERT INTO transfers (from_account, to_account, amount_cents, memo, idempotency_key, created_at)" +
          " VALUES (?, ?, ?, ?, ?, ?)",
        [fromId, toId, amountCents, memo, idempotencyKey, this.clock()],
      );
      this.db.execute("INSERT INTO entries (transfer_id, account_id, amount_cents) VALUES (?, ?, ?)", [transferId, fromId, -amountCents]);
      this.db.execute("INSERT INTO entries (transfer_id, account_id, amount_cents) VALUES (?, ?, ?)", [transferId, toId, amountCents]);
      return [transferId, true];
    });
    return [this.getTransfer(result[0]), result[1]];
  }

  getTransfer(transferId: number): Transfer {
    const row = this.db.one("SELECT * FROM transfers WHERE id = ?", [transferId]);
    if (!row) throw new NotFound(`no transfer ${transferId}`);
    return {
      id: Number(row.id), from: Number(row.from_account), to: Number(row.to_account),
      amount_cents: Number(row.amount_cents), amount: formatCents(Number(row.amount_cents)),
      memo: String(row.memo), created_at: String(row.created_at),
    };
  }

  /** The account's entries, newest first, each with the transfer it belongs to. */
  statement(accountId: number, limit = 50) {
    this.getAccount(accountId);
    const rows = this.db.all(
      "SELECT e.id, e.amount_cents, t.id AS transfer_id, t.memo, t.created_at," +
        " CASE WHEN e.amount_cents < 0 THEN t.to_account ELSE t.from_account END AS counterparty" +
        " FROM entries e JOIN transfers t ON t.id = e.transfer_id" +
        " WHERE e.account_id = ? ORDER BY e.id DESC LIMIT ?",
      [accountId, limit],
    );
    return rows.map((r) => ({
      entry: Number(r.id), transfer: Number(r.transfer_id), amount: formatCents(Number(r.amount_cents)),
      counterparty: Number(r.counterparty), memo: String(r.memo), at: String(r.created_at),
    }));
  }
}
