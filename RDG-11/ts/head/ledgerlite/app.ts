// Wiring: open the database, run the migrations, build the ledger and the API.
import { Api } from "./api.ts";
import { Database } from "./db.ts";
import { CachedRates, TableRates } from "./fx.ts";
import { type Clock, Ledger, utcNow } from "./service.ts";

export const FX_CACHE_TTL_SECONDS = 300;

export function createApp(dbPath = ":memory:", clock: Clock = utcNow,
  monotonic: () => number = () => performance.now() / 1000): Api {
  const db = new Database(dbPath);
  db.migrate();
  const table = new TableRates(db, clock);
  const rates = new CachedRates(table, FX_CACHE_TTL_SECONDS, monotonic);
  return new Api(new Ledger(db, rates, clock), table);
}
