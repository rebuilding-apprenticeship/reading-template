// Shared helpers for the pool's tests.
import { FakeDatabase } from "../pool/fakedb.ts";
import { Pool, type PoolConfig } from "../pool/pool.ts";

/** A monotonic clock (in ms) that only moves when a test says so. */
export class FakeClock {
  now = 5_000_000;
  read = (): number => this.now;
  advance(ms: number): void {
    this.now += ms;
  }
}

export const sleep = (ms: number): Promise<void> => new Promise((resolve) => setTimeout(resolve, ms));

/** A fresh database and a pool with no reaper timer (tests call reap() themselves). */
export function setup(config: Partial<PoolConfig> = {}, clock?: FakeClock): { db: FakeDatabase; pool: Pool } {
  const db = new FakeDatabase();
  const pool = new Pool(() => db.connect(), { minIdle: 0, ...config }, { clock: clock?.read, startReaper: false });
  return { db, pool };
}
