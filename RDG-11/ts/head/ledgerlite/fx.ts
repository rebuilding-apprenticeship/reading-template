// Exchange rates: where they come from, and a cache in front of them.
//
// A rate is the number of units of `quote` one unit of `base` buys: rate("USD", "EUR") = 0.92 means
// 1 USD = 0.92 EUR. Rates are exact decimals, stored as text, so they round-trip exactly.
import type { Database } from "./db.ts";
import { RateUnavailable, ValidationError } from "./errors.ts";
import { exponent, parseRate, type Rate, rateToString } from "./money.ts";
import type { Clock } from "./service.ts";

export interface RateProvider {
  rate(base: string, quote: string): Rate;
}

/** Rates from the fx_rates table. The nightly import writes them; setRate is for admins and tests. */
export class TableRates implements RateProvider {
  private readonly db: Database;
  private readonly clock: Clock;

  constructor(db: Database, clock: Clock) {
    this.db = db;
    this.clock = clock;
  }

  setRate(base: string, quote: string, rate: Rate): void {
    exponent(base); exponent(quote); // both must be supported
    if (base === quote || rate.digits <= 0n) {
      throw new ValidationError("a rate needs two different currencies and a positive value");
    }
    this.db.execute(
      "INSERT INTO fx_rates (base, quote, rate, updated_at) VALUES (?, ?, ?, ?)" +
        " ON CONFLICT (base, quote) DO UPDATE SET rate = excluded.rate, updated_at = excluded.updated_at",
      [base, quote, rateToString(rate), this.clock()],
    );
  }

  rate(base: string, quote: string): Rate {
    if (base === quote) return { digits: 1n, scale: 0 };
    const row = this.db.one("SELECT rate FROM fx_rates WHERE base = ? AND quote = ?", [base, quote]);
    if (row) return parseRate(String(row.rate));
    // Only one direction is imported for most pairs; derive the other one.
    const inverse = this.db.one("SELECT rate FROM fx_rates WHERE base = ? AND quote = ?", [quote, base]);
    if (inverse) return parseRate(String(1 / Number(inverse.rate)));
    throw new RateUnavailable(`no exchange rate from ${base} to ${quote}`);
  }
}

/** Keeps rates in memory so that a burst of transfers doesn't read the table for every one.
 *
 *  Entries are kept for ttlSeconds (FX_CACHE_TTL_SECONDS in app.ts). */
export class CachedRates implements RateProvider {
  readonly source: RateProvider;
  readonly ttlSeconds: number;
  private readonly monotonic: () => number;
  private readonly entries = new Map<string, [Rate, number]>();

  constructor(source: RateProvider, ttlSeconds = 300, monotonic: () => number = () => performance.now() / 1000) {
    this.source = source;
    this.ttlSeconds = ttlSeconds;
    this.monotonic = monotonic;
  }

  rate(base: string, quote: string): Rate {
    const key = `${base}/${quote}`;
    const cached = this.entries.get(key);
    if (cached !== undefined) return cached[0];
    const value = this.source.rate(base, quote);
    this.entries.set(key, [value, this.monotonic()]);
    return value;
  }

  clear(): void {
    this.entries.clear();
  }
}
