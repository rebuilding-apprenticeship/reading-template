// transactional(): run a service method inside one database transaction.
import type { Database } from "../db/database.ts";

/**
 * Wrap fn so everything it does through the repositories commits together, or not at all.
 *
 * Services apply it in their constructor (`this.add = transactional(db, this.add.bind(this))`), so
 * the method you read in the class body is not the one callers get. Calls nest: an inner
 * transactional method joins the outer transaction. Callbacks registered with db.afterCommit run
 * once the outermost one commits. fn must be synchronous: node:sqlite is, and a transaction must
 * never span an await, or another request's statements would land inside it.
 */
export function transactional<A extends unknown[], R>(db: Database, fn: (...args: A) => R): (...args: A) => R {
  const wrapped = (...args: A): R => db.transaction(() => fn(...args));
  Object.defineProperty(wrapped, "name", { value: fn.name.replace(/^bound /, "") });
  return wrapped;
}
