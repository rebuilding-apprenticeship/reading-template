// A fresh in-memory ledger with a fixed clock, and the API in front of it.
import type { Api } from "../ledgerlite/api.ts";
import { createApp } from "../ledgerlite/app.ts";
import type { Ledger } from "../ledgerlite/service.ts";

export const NOW = "2026-11-16T09:30:00Z";

export function makeApi(): Api {
  return createApp(":memory:", () => NOW);
}

/** Two accounts: alice with 100.00, bob with nothing. */
export function funded(ledger: Ledger): [number, number] {
  const alice = ledger.openAccount("alice").id;
  const bob = ledger.openAccount("bob").id;
  ledger.deposit(alice, 10_000);
  return [alice, bob];
}
