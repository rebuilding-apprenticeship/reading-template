// A connection pool for async code.
//
// Used by the ledger service's database layer: every request handler borrows a connection with
// `acquire()` (or `pool.withConnection(fn)`) and gives it back with `release()`.
//
// Design notes
// - JavaScript runs one callback at a time, so the pool needs no locks: a run of synchronous code
//   is atomic. What it does need is care at every `await`, because other tasks (requests, the
//   reaper, timers) run there. Connecting, pinging, resetting and closing all await.
// - `size` counts every connection the pool owns, including ones still being opened. A task that
//   decides to open a connection reserves the slot first (`size += 1`, before its first await), so
//   concurrent callers can never overshoot `maxSize`.
// - When the pool is exhausted, callers queue as waiters (FIFO). A returned connection is handed
//   directly to the oldest waiter instead of going back to the idle list, so a newly arriving
//   caller can't jump the queue.
// - A background reaper closes connections that have been idle too long (keeping at least
//   `minIdle`) or have outlived `maxLifetime`, and opens new ones to get back to `minIdle`.

import { DbError, type FakeConnection } from "./fakedb.ts";

/** No connection became available within the acquire timeout. */
export class PoolTimeout extends Error {
  override name = "PoolTimeout";
}

/** The pool has been closed. */
export class PoolClosed extends Error {
  override name = "PoolClosed";
}

export interface PoolConfig {
  maxSize: number;
  minIdle: number;
  acquireTimeoutMs: number;
  idleTimeoutMs: number; // the reaper closes connections idle longer than this (above minIdle)
  maxLifetimeMs: number; // no connection is used once it is older than this
  healthCheckAfterMs: number; // ping a connection on acquire if it has been idle this long
  reaperIntervalMs: number;
}

export const defaults: PoolConfig = {
  maxSize: 10,
  minIdle: 2,
  acquireTimeoutMs: 5000,
  idleTimeoutMs: 300_000,
  maxLifetimeMs: 1_800_000,
  healthCheckAfterMs: 30_000,
  reaperIntervalMs: 10_000,
};

export interface PoolStats {
  size: number; // connections the pool owns, including ones being opened
  idle: number;
  inUse: number;
  waiting: number;
  opened: number;
  closed: number;
  acquired: number;
  timeouts: number;
  discarded: number;
}

/** A connection owned by the pool. Callers use `execute`; the pool uses the rest. */
export class PooledConnection {
  readonly raw: FakeConnection;
  readonly createdAt: number;
  idleSince: number;

  constructor(raw: FakeConnection, now: number) {
    this.raw = raw;
    this.createdAt = now;
    this.idleSince = now;
  }

  execute(sql: string): Promise<void> {
    return this.raw.execute(sql);
  }
}

/**
 * A caller queued in acquire(). Whoever serves it calls `resolve` with a connection, or with null
 * if capacity was freed without a connection (the caller loops round and tries again).
 */
interface Waiter {
  resolve: (conn: PooledConnection | null) => void;
  reject: (err: Error) => void;
  timer: ReturnType<typeof setTimeout> | undefined;
}

export interface PoolOptions {
  clock?: () => number;
  startReaper?: boolean;
}

export class Pool {
  private readonly connect: () => Promise<FakeConnection>;
  private readonly config: PoolConfig;
  private readonly clock: () => number;
  private idle: PooledConnection[] = []; // oldest first, most recently returned last
  private readonly inUse = new Set<PooledConnection>();
  private readonly waiters: Waiter[] = [];
  private size = 0;
  private closed = false;
  private readonly counters = { opened: 0, closed: 0, acquired: 0, timeouts: 0, discarded: 0 };
  private reaper: ReturnType<typeof setInterval> | undefined;

  constructor(connect: () => Promise<FakeConnection>, config: Partial<PoolConfig> = {}, options: PoolOptions = {}) {
    this.connect = connect;
    this.config = { ...defaults, ...config };
    if (this.config.maxSize < 1) throw new RangeError("maxSize must be at least 1");
    if (this.config.minIdle < 0 || this.config.minIdle > this.config.maxSize) {
      throw new RangeError("minIdle must be between 0 and maxSize");
    }
    this.clock = options.clock ?? (() => performance.now());
    if (options.startReaper ?? true) {
      this.reaper = setInterval(() => {
        this.reap().catch(() => {}); // a failed pass is retried on the next interval
      }, this.config.reaperIntervalMs);
      this.reaper.unref();
    }
  }

  // --- borrowing ---------------------------------------------------------------------------------

  /** Borrow a connection, waiting up to `timeoutMs` (default: the configured one). */
  async acquire(timeoutMs?: number): Promise<PooledConnection> {
    const timeout = timeoutMs ?? this.config.acquireTimeoutMs;
    const deadline = this.clock() + timeout;
    for (;;) {
      if (this.closed) throw new PoolClosed("pool is closed");
      let conn: PooledConnection | null;
      if (this.idle.length > 0) {
        conn = this.idle.pop()!; // most recently used: warmest, least likely to be stale
      } else if (this.size < this.config.maxSize) {
        this.size += 1; // reserve the slot before the first await
        conn = await this.open();
      } else {
        conn = await this.enqueue(deadline, timeout);
        if (conn === null) continue; // capacity was freed for us; go round and take it
      }

      if (!(await this.usable(conn))) {
        this.discard(conn);
        if (this.clock() >= deadline) throw new PoolTimeout(`no healthy connection available within ${timeout}ms`);
        continue;
      }
      this.inUse.add(conn);
      this.counters.acquired += 1;
      return conn;
    }
  }

  private enqueue(deadline: number, timeout: number): Promise<PooledConnection | null> {
    return new Promise((resolve, reject) => {
      const waiter: Waiter = { resolve, reject, timer: undefined };
      waiter.timer = setTimeout(() => {
        // We timed out. Everyone who serves a waiter takes it off the queue and settles it in the
        // same synchronous step, and this callback can't run in the middle of someone else's
        // synchronous code. So if we are still queued nobody has picked us, and once we leave
        // nobody can. If we are not queued, we were served already and this reject is a no-op.
        const i = this.waiters.indexOf(waiter);
        if (i >= 0) this.waiters.splice(i, 1);
        this.counters.timeouts += 1;
        reject(new PoolTimeout(`no connection available within ${timeout}ms`));
      }, Math.max(0, deadline - this.clock()));
      this.waiters.push(waiter);
    });
  }

  /** Give a connection back. Its session is reset before anyone else can use it. */
  async release(conn: PooledConnection): Promise<void> {
    if (!this.inUse.delete(conn)) throw new Error(`connection ${conn.raw.id} is not checked out from this pool`);
    if (this.closed) {
      await this.closeConn(conn, true);
      return;
    }
    // Take the next waiter now, so that a caller arriving during the reset below can't take this
    // connection from someone who has waited longer.
    const waiter = this.waiters.shift();

    try {
      await conn.raw.reset(); // rolls back anything the caller left open
    } catch (err) {
      if (!(err instanceof DbError)) throw err;
      this.discard(conn, waiter);
      return;
    }

    conn.idleSince = this.clock();
    if (waiter !== undefined) {
      clearTimeout(waiter.timer);
      waiter.resolve(conn);
      return;
    }
    if (this.closed) {
      await this.closeConn(conn, true);
      return;
    }
    this.idle.push(conn);
  }

  async withConnection<T>(fn: (conn: PooledConnection) => Promise<T>, timeoutMs?: number): Promise<T> {
    const conn = await this.acquire(timeoutMs);
    try {
      return await fn(conn);
    } finally {
      await this.release(conn);
    }
  }

  // --- opening, checking and discarding ----------------------------------------------------------

  /** Open a connection for a slot the caller has already reserved in `size`. */
  private async open(): Promise<PooledConnection> {
    let raw: FakeConnection;
    try {
      raw = await this.connect();
    } catch (err) {
      this.size -= 1;
      this.wakeOne(); // the slot is free again: let a waiter try to open it
      throw err;
    }
    this.counters.opened += 1;
    return new PooledConnection(raw, this.clock());
  }

  private async usable(conn: PooledConnection): Promise<boolean> {
    const now = this.clock();
    if (now - conn.createdAt >= this.config.maxLifetimeMs) return false;
    if (now - conn.idleSince >= this.config.healthCheckAfterMs) {
      try {
        return await conn.raw.ping();
      } catch {
        return false;
      }
    }
    return true;
  }

  /** Drop a connection the pool owns and free its slot. Wakes `waiter` (or the next one). */
  private discard(conn: PooledConnection, waiter?: Waiter): void {
    this.size -= 1;
    this.counters.discarded += 1;
    this.inUse.delete(conn);
    if (waiter !== undefined) {
      clearTimeout(waiter.timer);
      waiter.resolve(null); // no connection: it will loop round and use the freed slot
    } else {
      this.wakeOne();
    }
    void this.closeConn(conn, false);
  }

  private wakeOne(): void {
    if (this.closed) return;
    const waiter = this.waiters.shift();
    if (waiter !== undefined) {
      clearTimeout(waiter.timer);
      waiter.resolve(null);
    }
  }

  private async closeConn(conn: PooledConnection, countSlot: boolean): Promise<void> {
    if (countSlot) this.size -= 1;
    this.counters.closed += 1;
    try {
      await conn.raw.close();
    } catch {
      // already gone
    }
  }

  // --- the reaper --------------------------------------------------------------------------------

  /**
   * One reaper pass: close stale idle connections, then top up to `minIdle`.
   * The reaper timer calls this every `reaperIntervalMs`. Tests call it directly.
   */
  async reap(): Promise<void> {
    if (this.closed) return;
    const now = this.clock();
    const expired: PooledConnection[] = [];
    const keep: PooledConnection[] = [];
    let surplus = this.idle.length - this.config.minIdle;
    for (const conn of this.idle) {
      // oldest first
      if (now - conn.createdAt >= this.config.maxLifetimeMs) {
        expired.push(conn);
      } else if (surplus > 0 && now - conn.idleSince >= this.config.idleTimeoutMs) {
        expired.push(conn);
        surplus -= 1;
      } else {
        keep.push(conn);
      }
    }
    this.idle = keep;
    this.size -= expired.length;
    const missing = Math.max(0, Math.min(this.config.minIdle - this.idle.length, this.config.maxSize - this.size));
    this.size += missing; // reserve the slots we're about to open

    await Promise.all(expired.map((conn) => this.closeConn(conn, false)));
    for (let i = 0; i < missing; i++) {
      let conn: PooledConnection;
      try {
        conn = await this.open();
      } catch {
        continue; // open() gave the slot back; try again next pass
      }
      if (this.closed) {
        await this.closeConn(conn, true);
        continue;
      }
      const waiter = this.waiters.shift();
      if (waiter !== undefined) {
        clearTimeout(waiter.timer);
        waiter.resolve(conn);
      } else {
        this.idle.push(conn);
      }
    }
  }

  // --- shutting down and reporting ---------------------------------------------------------------

  /** Close idle connections now, and in-use ones as they are released. Fails all waiters. */
  async close(): Promise<void> {
    if (this.closed) return;
    this.closed = true;
    if (this.reaper !== undefined) clearInterval(this.reaper);
    const idle = this.idle;
    this.idle = [];
    for (const waiter of this.waiters.splice(0)) {
      clearTimeout(waiter.timer);
      waiter.reject(new PoolClosed("pool closed while waiting"));
    }
    await Promise.all(idle.map((conn) => this.closeConn(conn, true)));
  }

  stats(): PoolStats {
    return {
      size: this.size,
      idle: this.idle.length,
      inUse: this.inUse.size,
      waiting: this.waiters.length,
      ...this.counters,
    };
  }

  get isClosed(): boolean {
    return this.closed;
  }
}
