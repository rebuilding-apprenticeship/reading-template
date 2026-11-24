// Tests for the CRM customer sync job.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { silent, START, world } from "./helpers.ts";
import { utc } from "../sandbox/fakeCrm.ts";
import { CrmError, SyncScheduler, TokenBucket, formatCrmTimestamp } from "./subject.ts";

describe("sync", () => {
  it("first sync imports all customers", async () => {
    const w = world();
    w.crm.seed(3);
    const result = await w.makeSync().run();
    assert.equal(result.customers, 3);
    assert.equal(w.store.count(), 3);
    assert.equal(w.store.get("c0002")?.email, "c0002@example.com");
  });

  it("running twice does not create duplicates", async () => {
    const w = world();
    w.crm.seed(5);
    const sync = w.makeSync();
    await sync.run();
    w.clock.advance(300_000);
    await sync.run();
    assert.equal(w.store.count(), 5);
  });

  it("first sync requests everything", async () => {
    const w = world();
    w.crm.seed(2);
    await w.makeSync().run();
    assert.equal("updated_since" in w.crm.requests[0], false);
  });

  it("incremental sync sends the watermark", async () => {
    const w = world();
    w.crm.seed(2);
    const sync = w.makeSync();
    const started = w.clock.now;
    await sync.run();
    w.clock.advance(300_000);
    await sync.run();
    assert.equal(w.crm.requests.at(-1)?.updated_since, utc(started));
  });

  it("incremental sync picks up changes", async () => {
    const w = world();
    w.crm.seed(3);
    const sync = w.makeSync();
    await sync.run();
    w.clock.advance(120_000);
    w.crm.put("c0002", { name: "Renamed Ltd" });
    w.clock.advance(180_000);
    await sync.run();
    assert.equal(w.store.get("c0002")?.name, "Renamed Ltd");
    assert.equal(w.store.count(), 3);
  });

  it("skips records without an id", async () => {
    const w = world();
    w.crm.seed(2);
    w.crm.customers.set("broken", { id: "", name: "x", email: "x", updated_at: utc(w.clock.now) });
    assert.equal((await w.makeSync().run()).customers, 2);
    assert.equal(w.store.count(), 2);
  });

  it("watermark is stored", async () => {
    const w = world();
    w.crm.seed(1);
    const result = await w.makeSync().run();
    assert.equal(w.store.getWatermark(), result.watermark);
  });
});

describe("retries", () => {
  it("retries server errors", async () => {
    const w = world();
    w.crm.seed(2);
    w.crm.failNext(2, 503);
    await w.makeSync().run();
    assert.equal(w.store.count(), 2);
    assert.equal(w.sleeps.length, 2);
  });

  it("retries rate limit responses", async () => {
    const w = world();
    w.crm.seed(2);
    w.crm.failNext(1, 429, 1);
    await w.makeSync().run();
    assert.equal(w.store.count(), 2);
    assert.deepEqual(w.crm.statusLog, [429, 200]);
  });

  it("backoff is exponential", async () => {
    const w = world();
    w.crm.seed(1);
    w.crm.failNext(3, 502);
    await w.makeSync().run();
    assert.deepEqual(w.sleeps, [500, 1000, 2000]);
  });

  it("connection errors are retried", async () => {
    const w = world();
    w.crm.seed(1);
    let calls = 0;
    const realGet = w.crm.get.bind(w.crm);
    w.crm.get = async (path, params) => {
      calls++;
      if (calls === 1) throw new Error("ECONNRESET");
      return realGet(path, params);
    };
    const page = await w.makeClient().fetchPage(1, 50);
    assert.equal(page.customers.length, 1);
  });

  it("permanent errors raise", async () => {
    const w = world();
    w.crm.failNext(1, 401);
    await assert.rejects(w.makeSync().run(), CrmError);
  });
});

describe("store", () => {
  it("upsert is idempotent", () => {
    const { store } = world();
    const record = { id: "c1", name: "A", email: "a@example.com", updated_at: "2026-11-16T09:00:00" };
    store.upsertMany([record]);
    store.upsertMany([record, { ...record, name: "B" }]);
    assert.equal(store.count(), 1);
    assert.equal(store.get("c1")?.name, "B");
  });
});

describe("rate limiting", () => {
  const manual = () => {
    const t = { now: 0, slept: [] as number[] };
    return {
      t,
      options: { clock: () => t.now, sleep: async (ms: number) => { t.slept.push(ms); t.now += ms; } },
    };
  };

  it("allows a burst", async () => {
    const { t, options } = manual();
    const bucket = new TokenBucket(2, 3, options);
    for (let i = 0; i < 3; i++) await bucket.acquire();
    assert.deepEqual(t.slept, []);
  });

  it("spaces requests after the burst", async () => {
    const { t, options } = manual();
    const bucket = new TokenBucket(2, 1, options);
    for (let i = 0; i < 5; i++) await bucket.acquire();
    assert.ok(Math.abs(t.now - 2000) < 1e-6, `expected 2000 ms of waiting, got ${t.now}`);
  });

  it("rejects bad settings", () => {
    assert.throws(() => new TokenBucket(0, 1), RangeError);
  });
});

describe("scheduling", () => {
  it("runs repeatedly and survives failures", async () => {
    let calls = 0;
    let done!: () => void;
    const ran = new Promise<void>((resolve) => (done = resolve));
    const scheduler = new SyncScheduler(async () => {
      calls++;
      if (calls === 1) throw new Error("CRM down");
      if (calls >= 3) done();
    }, { intervalMs: 10, log: silent });
    scheduler.start();
    let timer: ReturnType<typeof setTimeout> | undefined;
    const timeout = new Promise((_, reject) => (timer = setTimeout(() => reject(new Error("the scheduler stopped running the job")), 2000)));
    await Promise.race([ran, timeout]).finally(() => clearTimeout(timer));
    await scheduler.stop();
    assert.equal(scheduler.failures, 1);
    assert.ok(scheduler.runs >= 3);
  });
});

it("formatCrmTimestamp", () => {
  assert.equal(formatCrmTimestamp(START), "2026-11-16T09:00:00");
});
