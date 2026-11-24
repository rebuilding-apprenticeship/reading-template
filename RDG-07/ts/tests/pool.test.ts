// Tests for the connection pool. Run with: python run.py run RDG-07
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { PoolClosed, PoolTimeout } from "../pool/pool.ts";
import { FakeClock, setup, sleep } from "./helpers.ts";

describe("Pool", () => {
  it("reuses a released connection", async () => {
    const { db, pool } = setup({ maxSize: 2 });
    const first = await pool.acquire();
    await pool.release(first);
    assert.equal(await pool.acquire(), first);
    assert.equal(db.opened, 1);
  });

  it("opens lazily up to maxSize", async () => {
    const { pool } = setup({ maxSize: 3 });
    const conns = await Promise.all([pool.acquire(), pool.acquire(), pool.acquire()]);
    assert.equal(new Set(conns.map((c) => c.raw.id)).size, 3);
    assert.equal(pool.stats().size, 3);
    for (const c of conns) await pool.release(c);
    assert.equal(pool.stats().idle, 3);
    assert.equal(pool.stats().inUse, 0);
  });

  it("never opens more than maxSize under contention", async () => {
    const { db, pool } = setup({ maxSize: 4 });
    db.connectLatency = () => 5;
    let peak = 0;
    const worker = async () => {
      for (let i = 0; i < 20; i++) {
        await pool.withConnection(async (conn) => {
          await conn.execute("SELECT 1");
          peak = Math.max(peak, pool.stats().size);
          await sleep(0);
        }, 2000);
      }
    };
    await Promise.all(Array.from({ length: 10 }, worker));
    assert.ok(peak <= 4);
    assert.ok(db.opened <= 4);
    const s = pool.stats();
    assert.equal(s.inUse, 0);
    assert.equal(s.waiting, 0);
    assert.equal(s.idle, s.size);
  });

  it("times out when exhausted", async () => {
    const { pool } = setup({ maxSize: 1 });
    const held = await pool.acquire();
    const started = performance.now();
    await assert.rejects(pool.acquire(50), PoolTimeout);
    assert.ok(performance.now() - started >= 45);
    assert.equal(pool.stats().timeouts, 1);
    assert.equal(pool.stats().waiting, 0);
    await pool.release(held);
  });

  it("hands a released connection to the waiter", async () => {
    const { pool } = setup({ maxSize: 1 });
    const held = await pool.acquire();
    const pending = pool.acquire(2000);
    await sleep(10);
    assert.equal(pool.stats().waiting, 1);
    await pool.release(held);
    assert.equal(await pending, held);
    assert.equal(pool.stats().inUse, 1);
  });

  it("serves waiters in order", async () => {
    const { pool } = setup({ maxSize: 1 });
    const held = await pool.acquire();
    const order: string[] = [];
    const waitForIt = async (name: string) => {
      const conn = await pool.acquire(2000);
      order.push(name);
      await sleep(5);
      await pool.release(conn);
    };
    const all = ["a", "b", "c"].map(waitForIt);
    await sleep(10);
    await pool.release(held);
    await Promise.all(all);
    assert.deepEqual(order, ["a", "b", "c"]);
  });

  it("rolls back an open transaction on release", async () => {
    const { pool } = setup({ maxSize: 1 });
    const conn = await pool.acquire();
    await conn.execute("BEGIN");
    await conn.execute("UPDATE accounts SET balance = 0");
    await pool.release(conn);
    const again = await pool.acquire();
    assert.equal(again.raw.inTransaction, false);
    assert.equal(again.raw.statements.at(-1), "ROLLBACK");
  });

  it("replaces a connection that breaks during reset", async () => {
    const { pool } = setup({ maxSize: 1 });
    const conn = await pool.acquire();
    conn.raw.broken = true;
    await pool.release(conn);
    assert.equal(pool.stats().size, 0);
    assert.equal(pool.stats().discarded, 1);
    const fresh = await pool.acquire();
    assert.notEqual(fresh, conn);
    assert.equal(fresh.raw.broken, false);
  });

  it("gives the slot of a connection broken during reset to the waiter", async () => {
    const { db, pool } = setup({ maxSize: 1 });
    const held = await pool.acquire();
    const pending = pool.acquire(2000);
    await sleep(10);
    held.raw.broken = true;
    await pool.release(held);
    const got = await pending;
    assert.notEqual(got, held);
    assert.equal(db.opened, 2);
  });

  it("doesn't ping a recently used connection", async () => {
    const clock = new FakeClock();
    const { pool } = setup({ maxSize: 2, healthCheckAfterMs: 30_000 }, clock);
    const conn = await pool.acquire();
    await pool.release(conn);
    conn.raw.broken = true;
    clock.advance(10_000);
    assert.equal(await pool.acquire(), conn); // the caller finds out on first use
  });

  it("pings a long-idle connection and replaces it if dead", async () => {
    const clock = new FakeClock();
    const { pool } = setup({ maxSize: 2, healthCheckAfterMs: 30_000 }, clock);
    const conn = await pool.acquire();
    await pool.release(conn);
    conn.raw.broken = true;
    clock.advance(31_000);
    assert.notEqual(await pool.acquire(), conn);
    assert.equal(pool.stats().discarded, 1);
  });

  it("doesn't hand out a connection older than maxLifetime", async () => {
    const clock = new FakeClock();
    const { pool } = setup({ maxSize: 2, maxLifetimeMs: 100_000, healthCheckAfterMs: 1_000_000 }, clock);
    const conn = await pool.acquire();
    await pool.release(conn);
    clock.advance(100_000);
    assert.notEqual(await pool.acquire(), conn);
    await sleep(0);
    assert.equal(conn.raw.isClosed, true);
  });

  it("reaper closes idle connections above minIdle", async () => {
    const clock = new FakeClock();
    const { db, pool } = setup({ maxSize: 4, minIdle: 1, idleTimeoutMs: 60_000 }, clock);
    const conns = await Promise.all([pool.acquire(), pool.acquire(), pool.acquire()]);
    for (const c of conns) await pool.release(c);
    clock.advance(61_000);
    await pool.reap();
    assert.equal(pool.stats().idle, 1);
    assert.equal(pool.stats().size, 1);
    assert.equal(db.openConnections, 1);
  });

  it("reaper tops up to minIdle", async () => {
    const { pool } = setup({ maxSize: 4, minIdle: 2 });
    await pool.reap();
    assert.equal(pool.stats().idle, 2);
    assert.equal(pool.stats().size, 2);
  });

  it("reaper replaces connections past maxLifetime", async () => {
    const clock = new FakeClock();
    const { db, pool } = setup({ maxSize: 4, minIdle: 2, maxLifetimeMs: 100_000 }, clock);
    await pool.reap();
    clock.advance(100_000);
    await pool.reap();
    assert.equal(pool.stats().idle, 2);
    assert.equal(db.opened, 4);
    assert.equal(db.openConnections, 2);
  });

  it("close fails waiters and closes connections as they come back", async () => {
    const { pool } = setup({ maxSize: 1 });
    const held = await pool.acquire();
    const pending = pool.acquire(2000);
    await sleep(10);
    await pool.close();
    await assert.rejects(pending, PoolClosed);
    await pool.release(held);
    assert.equal(held.raw.isClosed, true);
    assert.equal(pool.stats().size, 0);
    await assert.rejects(pool.acquire(), PoolClosed);
  });

  it("rejects releasing a connection it didn't lend", async () => {
    const { pool } = setup({ maxSize: 1 });
    const other = setup({ maxSize: 1 }).pool;
    const conn = await other.acquire();
    await assert.rejects(pool.release(conn));
    await other.release(conn);
  });

  it("rejects a double release", async () => {
    const { pool } = setup({ maxSize: 1 });
    const conn = await pool.acquire();
    await pool.release(conn);
    await assert.rejects(pool.release(conn));
  });

  it("gives the slot back when connecting fails", async () => {
    const { db, pool } = setup({ maxSize: 1 });
    db.failConnect = true;
    await assert.rejects(pool.acquire());
    assert.equal(pool.stats().size, 0);
    db.failConnect = false;
    assert.ok(await pool.acquire());
  });
});
