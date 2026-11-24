// The ledger. Every rule about money lives here; the API only translates.
import type { Database, Row } from "./db.ts";
import { Conflict, InsufficientFunds, NotFound, ValidationError } from "./errors.ts";
import type { RateProvider } from "./fx.ts";
import { convert, DEFAULT_CURRENCY, display, exponent, formatMinor, type Money, parseAmount, rateToString } from "./money.ts";

export const EXTERNAL = "@external";

export type Clock = () => string;
export const utcNow: Clock = () => new Date().toISOString().replace(/\.\d+Z$/, "Z");

export interface Account {
  id: number; name: string; currency: string; balance_minor: number; balance: string; allow_overdraft: boolean; closed: boolean;
}
export interface Transfer {
  id: number; from: number; to: number; amount_minor: number; currency: string; amount: string;
  fx_rate: string | null; memo: string; created_at: string;
}

export class Ledger {
  readonly db: Database;
  readonly rates: RateProvider;
  readonly clock: Clock;

  constructor(db: Database, rates: RateProvider, clock: Clock = utcNow) {
    this.db = db;
    this.rates = rates;
    this.clock = clock;
  }

  // --- accounts ---------------------------------------------------------------------------------

  openAccount(name: string, allowOverdraft = false, currency = DEFAULT_CURRENCY): Account {
    name = name.trim();
    if (!name || name.startsWith("@")) throw new ValidationError("account names can't be empty or start with @");
    exponent(currency); // throws UnsupportedCurrency
    const id = this.db.transaction(() => {
      if (this.db.one("SELECT 1 FROM accounts WHERE name = ?", [name])) {
        throw new Conflict(`there is already an account called '${name}'`);
      }
      return this.db.execute("INSERT INTO accounts (name, allow_overdraft, currency, created_at) VALUES (?, ?, ?, ?)",
        [name, allowOverdraft ? 1 : 0, currency, this.clock()]);
    });
    return this.getAccount(id);
  }

  getAccount(accountId: number): Account {
    const row = this.db.one("SELECT * FROM accounts WHERE id = ?", [accountId]);
    if (!row) throw new NotFound(`no account ${accountId}`);
    const balance = this.balance(accountId);
    const currency = String(row.currency);
    return {
      id: Number(row.id), name: String(row.name), currency, balance_minor: balance, balance: formatMinor(balance, currency),
      allow_overdraft: Boolean(row.allow_overdraft), closed: row.closed_at !== null,
    };
  }

  /** In the account's currency, minor units. Every entry on an account is in its currency. */
  balance(accountId: number): number {
    return Number(this.db.one("SELECT COALESCE(SUM(amount_minor), 0) AS b FROM entries WHERE account_id = ?", [accountId])!.b);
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

  /** The outside world, one account per currency (@external for USD, as before). */
  private external(currency: string): number {
    const name = currency === DEFAULT_CURRENCY ? EXTERNAL : `${EXTERNAL}:${currency}`;
    const row = this.db.one("SELECT id FROM accounts WHERE name = ?", [name]);
    if (row) return Number(row.id);
    return this.db.execute("INSERT INTO accounts (name, allow_overdraft, currency, created_at) VALUES (?, 1, ?, ?)",
      [name, currency, this.clock()]);
  }

  currencyOf(accountId: number): string {
    const row = this.db.one("SELECT currency FROM accounts WHERE id = ?", [accountId]);
    if (!row) throw new NotFound(`no account ${accountId}`);
    return String(row.currency);
  }

  // --- transfers --------------------------------------------------------------------------------

  deposit(accountId: number, amountMinor: number, idempotencyKey: string | null = null): [Transfer, boolean] {
    return this.db.transaction(() => {
      const currency = this.currencyOf(accountId);
      return this.transfer(this.external(currency), accountId, amountMinor, currency, idempotencyKey, "deposit");
    });
  }

  /** Move an amount from one account to another. Returns [transfer, created].
   *
   *  `currency` is the currency the amount is in: the source account's (the default) or the
   *  destination's. If the accounts' currencies differ, the other side is converted at the current
   *  rate. A retry with the same idempotency key and the same request returns the original
   *  transfer and created=false. */
  transfer(fromId: number, toId: number, amountMinor: number, currency: string | null = null,
    idempotencyKey: string | null = null, memo = ""): [Transfer, boolean] {
    if (amountMinor <= 0) throw new ValidationError("amount must be greater than zero");
    if (fromId === toId) throw new ValidationError("can't transfer from an account to itself");
    const result = this.db.transaction((): [number, boolean] => {
      if (idempotencyKey !== null) {
        const prior = this.db.one("SELECT * FROM transfers WHERE idempotency_key = ?", [idempotencyKey]);
        if (prior) {
          if (Number(prior.from_account) !== fromId || Number(prior.to_account) !== toId || Number(prior.amount_minor) !== amountMinor) {
            throw new Conflict("this idempotency key was used for a different request");
          }
          return [Number(prior.id), false];
        }
      }
      const source = this.openRow(fromId);
      const target = this.openRow(toId);
      const sourceCurrency = String(source.currency), targetCurrency = String(target.currency);
      currency ??= sourceCurrency;
      if (currency !== sourceCurrency && currency !== targetCurrency) {
        throw new ValidationError(`amount must be in ${sourceCurrency} or ${targetCurrency}`);
      }
      const amount: Money = { minor: amountMinor, currency };
      const debit = convert(amount, sourceCurrency, this.rates.rate(currency, sourceCurrency));
      const credit = convert(amount, targetCurrency, this.rates.rate(currency, targetCurrency));
      if (!source.allow_overdraft && this.balance(fromId) < amount.minor) {
        throw new InsufficientFunds(`account ${source.name} has ${formatMinor(this.balance(fromId), sourceCurrency)}`);
      }
      const transferId = this.db.execute(
        "INSERT INTO transfers (from_account, to_account, amount_minor, currency, memo, idempotency_key," +
          " created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
        [fromId, toId, amount.minor, currency, memo, idempotencyKey, this.clock()],
      );
      this.entry(transferId, fromId, { minor: -debit.minor, currency: debit.currency });
      this.entry(transferId, toId, credit);
      return [transferId, true];
    });
    return [this.getTransfer(result[0]), result[1]];
  }

  private entry(transferId: number, accountId: number, amount: Money): void {
    this.db.execute("INSERT INTO entries (transfer_id, account_id, amount_minor, currency) VALUES (?, ?, ?, ?)",
      [transferId, accountId, amount.minor, amount.currency]);
  }

  /** What `amountText` in `source` would be in `target` at the current rate. Changes nothing. */
  quote(source: string, target: string, amountText: string) {
    const minor = parseAmount(amountText, source);
    const rate = this.rates.rate(source, target);
    const converted = display(BigInt(minor) * rate.digits, 10n ** BigInt(exponent(source) + rate.scale), target);
    return { from: source, to: target, amount: amountText.trim(), converted, rate: rateToString(rate) };
  }

  getTransfer(transferId: number): Transfer {
    const row = this.db.one("SELECT * FROM transfers WHERE id = ?", [transferId]);
    if (!row) throw new NotFound(`no transfer ${transferId}`);
    const currency = String(row.currency);
    return {
      id: Number(row.id), from: Number(row.from_account), to: Number(row.to_account),
      amount_minor: Number(row.amount_minor), currency, amount: formatMinor(Number(row.amount_minor), currency),
      fx_rate: row.fx_rate === null ? null : String(row.fx_rate), memo: String(row.memo), created_at: String(row.created_at),
    };
  }

  /** The account's entries, newest first, each with the transfer it belongs to. */
  statement(accountId: number, limit = 50) {
    this.getAccount(accountId);
    const rows = this.db.all(
      "SELECT e.id, e.amount_minor, e.currency, t.id AS transfer_id, t.memo, t.fx_rate, t.created_at," +
        " CASE WHEN e.amount_minor < 0 THEN t.to_account ELSE t.from_account END AS counterparty" +
        " FROM entries e JOIN transfers t ON t.id = e.transfer_id" +
        " WHERE e.account_id = ? ORDER BY e.id DESC LIMIT ?",
      [accountId, limit],
    );
    return rows.map((r) => ({
      entry: Number(r.id), transfer: Number(r.transfer_id), amount: formatMinor(Number(r.amount_minor), String(r.currency)),
      currency: String(r.currency), counterparty: Number(r.counterparty), memo: String(r.memo),
      fx_rate: r.fx_rate === null ? null : String(r.fx_rate), at: String(r.created_at),
    }));
  }
}
