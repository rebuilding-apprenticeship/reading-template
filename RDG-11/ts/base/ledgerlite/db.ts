// SQLite access: one connection, explicit transactions, and numbered SQL migrations.
//
// node:sqlite is synchronous, so a transaction is a synchronous function and can't be interleaved
// with another one.
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { DatabaseSync, type SQLInputValue } from "node:sqlite";
import { fileURLToPath } from "node:url";

export type Row = Record<string, SQLInputValue>;

export const MIGRATIONS = fileURLToPath(new URL("./migrations", import.meta.url));

export class Database {
  readonly conn: DatabaseSync;
  private depth = 0;

  constructor(path = ":memory:") {
    this.conn = new DatabaseSync(path);
    this.conn.exec("PRAGMA foreign_keys = ON");
  }

  /** Runs a statement; returns the new row's id for an INSERT. */
  execute(sql: string, params: SQLInputValue[] = []): number {
    return Number(this.conn.prepare(sql).run(...params).lastInsertRowid);
  }

  one(sql: string, params: SQLInputValue[] = []): Row | null {
    return (this.conn.prepare(sql).get(...params) as Row | undefined) ?? null;
  }

  all(sql: string, params: SQLInputValue[] = []): Row[] {
    return this.conn.prepare(sql).all(...params) as Row[];
  }

  /** BEGIN IMMEDIATE … COMMIT, or ROLLBACK if fn throws. A nested call joins the outer one. */
  transaction<T>(fn: () => T): T {
    if (this.depth > 0) {
      this.depth++;
      try {
        return fn();
      } finally {
        this.depth--;
      }
    }
    this.conn.exec("BEGIN IMMEDIATE");
    this.depth = 1;
    try {
      const result = fn();
      this.conn.exec("COMMIT");
      return result;
    } catch (e) {
      this.conn.exec("ROLLBACK");
      throw e;
    } finally {
      this.depth = 0;
    }
  }

  /** Apply every NNN_*.sql file not yet recorded in schema_migrations, in name order, one
   *  transaction per file. Returns the names applied. */
  migrate(directory = MIGRATIONS): string[] {
    this.conn.exec("CREATE TABLE IF NOT EXISTS schema_migrations (name TEXT PRIMARY KEY)");
    const done = new Set(this.all("SELECT name FROM schema_migrations").map((r) => String(r.name)));
    const applied: string[] = [];
    for (const name of readdirSync(directory).filter((f) => /^\d{3}_.*\.sql$/.test(f)).sort()) {
      if (done.has(name)) continue;
      this.transaction(() => {
        this.conn.exec(readFileSync(join(directory, name), "utf8"));
        this.execute("INSERT INTO schema_migrations (name) VALUES (?)", [name]);
      });
      applied.push(name);
    }
    return applied;
  }
}
