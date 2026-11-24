/** SQLite persistence for synced customers and the sync watermark (Node's built-in node:sqlite). */
import { DatabaseSync } from "node:sqlite";
import type { Customer } from "./client.ts";

const SCHEMA = `
CREATE TABLE IF NOT EXISTS customers (
    crm_id     TEXT PRIMARY KEY,
    email      TEXT NOT NULL,
    name       TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    synced_at  REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS sync_state (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
`;

export const WATERMARK_KEY = "customers.updated_since";

export interface StoredCustomer {
  crm_id: string;
  email: string;
  name: string;
  updated_at: string;
  synced_at: number;
}

/**
 * Stores customers keyed by their CRM id.
 *
 * Writes are upserts on `crm_id`, so syncing the same record twice (for example
 * when the CRM returns overlapping pages) can never create a duplicate row.
 */
export class CustomerStore {
  private readonly db: DatabaseSync;

  constructor(path = ":memory:") {
    this.db = new DatabaseSync(path);
    this.db.exec(SCHEMA);
  }

  upsertMany(customers: Customer[]): number {
    if (customers.length === 0) return 0;
    const insert = this.db.prepare(`
      INSERT INTO customers (crm_id, email, name, updated_at, synced_at)
      VALUES (?, ?, ?, ?, ?)
      ON CONFLICT (crm_id) DO UPDATE SET
          email = excluded.email,
          name = excluded.name,
          updated_at = excluded.updated_at,
          synced_at = excluded.synced_at
    `);
    // One transaction per page: either the whole page is stored or none of it.
    this.db.exec("BEGIN");
    try {
      for (const c of customers) {
        insert.run(c.id, c.email ?? "", c.name ?? "", c.updated_at, Date.now() / 1000);
      }
      this.db.exec("COMMIT");
    } catch (err) {
      this.db.exec("ROLLBACK");
      throw err;
    }
    return customers.length;
  }

  get(crmId: string): StoredCustomer | undefined {
    const row = this.db.prepare("SELECT * FROM customers WHERE crm_id = ?").get(crmId);
    return row ? ({ ...row } as unknown as StoredCustomer) : undefined;
  }

  count(): number {
    const row = this.db.prepare("SELECT COUNT(*) AS n FROM customers").get() as { n: number };
    return Number(row.n);
  }

  getWatermark(): string | undefined {
    const row = this.db.prepare("SELECT value FROM sync_state WHERE key = ?").get(WATERMARK_KEY) as
      | { value: string }
      | undefined;
    return row?.value;
  }

  setWatermark(value: string): void {
    this.db
      .prepare("INSERT INTO sync_state (key, value) VALUES (?, ?) ON CONFLICT (key) DO UPDATE SET value = excluded.value")
      .run(WATERMARK_KEY, value);
  }

  close(): void {
    this.db.close();
  }
}
