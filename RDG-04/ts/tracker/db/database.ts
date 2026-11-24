// The database: SQLite through node:sqlite, one connection, explicit transactions.
//
// node:sqlite is synchronous, so a statement never yields to another request. A transaction is a
// synchronous function (see transaction()), so it can't be interleaved with another one either.
import { readFileSync } from "node:fs";
import { DatabaseSync, type SQLInputValue } from "node:sqlite";
import type { Log } from "../logs.ts";

export type Row = Record<string, SQLInputValue>;

const SCHEMA = new URL("./schema.sql", import.meta.url);

export class Database {
  private readonly conn: DatabaseSync;
  private readonly log: Log;
  private depth = 0;
  private afterCommitQueue: Array<() => void> = [];

  constructor(path: string, log: Log) {
    this.conn = new DatabaseSync(path);
    this.conn.exec("PRAGMA foreign_keys = ON");
    this.log = log;
  }

  execute(sql: string, params: SQLInputValue[] = []): void {
    this.log.sql(sql, params);
    this.conn.prepare(sql).run(...params);
  }

  one(sql: string, params: SQLInputValue[] = []): Row | null {
    this.log.sql(sql, params);
    return (this.conn.prepare(sql).get(...params) as Row | undefined) ?? null;
  }

  all(sql: string, params: SQLInputValue[] = []): Row[] {
    this.log.sql(sql, params);
    return this.conn.prepare(sql).all(...params) as Row[];
  }

  insert(sql: string, params: SQLInputValue[] = []): number {
    this.log.sql(sql, params);
    return Number(this.conn.prepare(sql).run(...params).lastInsertRowid);
  }

  /** BEGIN … COMMIT around fn. Nested calls join the outer transaction. */
  transaction<T>(fn: () => T): T {
    if (this.depth > 0) {
      this.depth++;
      try {
        return fn();
      } finally {
        this.depth--;
      }
    }
    this.execute("BEGIN IMMEDIATE");
    this.depth = 1;
    this.afterCommitQueue = [];
    let result: T;
    try {
      result = fn();
    } catch (err) {
      this.depth = 0;
      this.afterCommitQueue = [];
      this.execute("ROLLBACK");
      throw err;
    }
    this.depth = 0;
    this.execute("COMMIT");
    const callbacks = this.afterCommitQueue;
    this.afterCommitQueue = [];
    for (const fn of callbacks) fn();
    return result;
  }

  /** Run fn when the current transaction commits (at once, if there isn't one). */
  afterCommit(fn: () => void): void {
    if (this.depth > 0) this.afterCommitQueue.push(fn);
    else fn();
  }

  migrate(): void {
    this.conn.exec(readFileSync(SCHEMA, "utf8"));
  }

  close(): void {
    this.conn.close();
  }
}
