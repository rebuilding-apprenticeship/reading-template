// Wiring: open the database, run the migrations, build the ledger and the API.
import { Api } from "./api.ts";
import { Database } from "./db.ts";
import { type Clock, Ledger, utcNow } from "./service.ts";

export function createApp(dbPath = ":memory:", clock: Clock = utcNow): Api {
  const db = new Database(dbPath);
  db.migrate();
  return new Api(new Ledger(db, clock));
}
