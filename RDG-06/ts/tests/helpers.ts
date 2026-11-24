// Shared test helpers for crmsync. Import this first in every test file.
import { FakeCrm } from "../sandbox/fakeCrm.ts";
import { CrmClient, CustomerStore, CustomerSync, TokenBucket } from "./subject.ts";

// Run every test in UTC so results don't depend on the developer's timezone.
process.env.TZ = "UTC";

export const START = 1794819600000; // 2026-11-16T09:00:00Z

export const silent = { info() {}, warn() {}, error() {} };

/** Wall-clock time that only moves when a test says so. */
export class FakeClock {
  now: number;
  constructor(start = START) {
    this.now = start;
  }
  read = (): number => this.now;
  advance(ms: number): void {
    this.now += ms;
  }
}

export interface World {
  clock: FakeClock;
  crm: FakeCrm;
  store: InstanceType<typeof CustomerStore>;
  sleeps: number[]; // every backoff sleep the client asked for, in ms
  makeClient(options?: Record<string, unknown>): InstanceType<typeof CrmClient>;
  makeSync(perPage?: number, clientOptions?: Record<string, unknown>): InstanceType<typeof CustomerSync>;
}

/** A fresh fake CRM, store and clock for one test. */
export function world(): World {
  const clock = new FakeClock();
  const crm = new FakeCrm({ clock: clock.read });
  const store = new CustomerStore(":memory:");
  const sleeps: number[] = [];
  const makeClient = (options: Record<string, unknown> = {}) =>
    new CrmClient(crm, new TokenBucket(1000, 1000), {
      sleep: async (ms: number) => void sleeps.push(ms),
      jitter: () => 1,
      log: silent,
      ...options,
    });
  const makeSync = (perPage = 50, clientOptions: Record<string, unknown> = {}) =>
    new CustomerSync(makeClient(clientOptions), store, { perPage, clock: clock.read, log: silent });
  return { clock, crm, store, sleeps, makeClient, makeSync };
}
