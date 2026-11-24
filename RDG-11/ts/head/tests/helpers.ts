// A fresh in-memory ledger with a fixed clock, and the API in front of it.
import type { Api } from "../ledgerlite/api.ts";
import { createApp } from "../ledgerlite/app.ts";
import { parseRate } from "../ledgerlite/money.ts";
import type { Ledger } from "../ledgerlite/service.ts";

export const NOW = "2026-11-16T09:30:00Z";

/** A monotonic clock the test moves by hand. */
export class FakeMonotonic {
  now = 1000;
  read = () => this.now;
  advance(seconds: number) {
    this.now += seconds;
  }
}

export function makeApi(monotonic = new FakeMonotonic()): Api {
  return createApp(":memory:", () => NOW, monotonic.read);
}

/** The rates the multi-currency tests use, written to the fx_rates table. */
export function withRates(api: Api): Api {
  api.rates.setRate("USD", "EUR", parseRate("0.92"));
  api.rates.setRate("GBP", "USD", parseRate("1.27"));
  api.rates.setRate("EUR", "USD", parseRate("1.5"));
  api.rates.setRate("JPY", "USD", parseRate("0.0068"));
  return api;
}

/** Two accounts: alice with 100.00, bob with nothing. */
export function funded(ledger: Ledger): [number, number] {
  const alice = ledger.openAccount("alice").id;
  const bob = ledger.openAccount("bob").id;
  ledger.deposit(alice, 10_000);
  return [alice, bob];
}
