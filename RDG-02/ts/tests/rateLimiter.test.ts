// Tests for RateLimiter. The clock is Date.now(), controlled with node:test's fake timers:
// freezeTime() pins it, mock.timers.tick(ms) moves it forward.
import { afterEach, beforeEach, describe, it, mock } from "node:test";
import assert from "node:assert/strict";
import { RateLimiter } from "./subject.ts";
import { drain, freezeTime, sec } from "./helpers.ts";

beforeEach(() => freezeTime());
afterEach(() => mock.timers.reset());

const near = (actual: number, expected: number) =>
  assert.ok(Math.abs(actual - expected) < 1e-6, `expected about ${expected}, got ${actual}`);

describe("construction", () => {
  for (const rate of [0, -1, -0.5]) {
    it(`rejects rate ${rate}`, () => {
      assert.throws(() => new RateLimiter(rate, 5), RangeError);
    });
  }
  for (const burst of [0, -3]) {
    it(`rejects burst ${burst}`, () => {
      assert.throws(() => new RateLimiter(1, burst), RangeError);
    });
  }
  it("rejects maxKeys below one", () => {
    assert.throws(() => new RateLimiter(1, 5, { maxKeys: 0 }), RangeError);
  });
  it("accepts a fractional rate", () => {
    const lim = new RateLimiter(0.5, 1);
    assert.ok(lim.allow("k"));
    assert.ok(!lim.allow("k"));
    mock.timers.tick(sec(2));
    assert.ok(lim.allow("k"));
  });
  it("tracks no keys at first", () => {
    assert.equal(new RateLimiter(1, 5).size, 0);
  });
  it("works with an injected clock instead of Date.now", () => {
    let t = 0;
    const lim = new RateLimiter(1, 1, { now: () => t });
    assert.ok(lim.allow("k"));
    assert.ok(!lim.allow("k"));
    t += 1000;
    assert.ok(lim.allow("k"));
  });
});

describe("spending tokens", () => {
  it("starts a new key full", () => {
    assert.equal(drain(new RateLimiter(1, 5), "k"), 5);
  });
  it("counts remaining down", () => {
    const lim = new RateLimiter(1, 5);
    assert.deepEqual([1, 2, 3, 4, 5].map(() => lim.acquire("k").remaining), [4, 3, 2, 1, 0]);
  });
  it("gives an allowed decision zero retryAfterMs", () => {
    const d = new RateLimiter(1, 5).acquire("k");
    assert.ok(d.allowed);
    assert.equal(d.retryAfterMs, 0);
  });
  it("tells a refused caller how long to wait", () => {
    const lim = new RateLimiter(2, 1);
    lim.acquire("k");
    const d = lim.acquire("k");
    assert.ok(!d.allowed);
    assert.equal(d.remaining, 0);
    near(d.retryAfterMs, 500);
  });
  const waits: [number, number, number][] = [
    [1, 1, 1000],
    [2, 1, 500],
    [4, 2, 500],
    [0.5, 1, 2000],
    [10, 3, 300],
  ];
  for (const [rate, cost, expected] of waits) {
    it(`waits ${expected}ms for cost ${cost} at rate ${rate}`, () => {
      const lim = new RateLimiter(rate, 3);
      drain(lim, "k");
      near(lim.acquire("k", cost).retryAfterMs, expected);
    });
  }
  it("doesn't consume on a refused request", () => {
    const lim = new RateLimiter(1, 3);
    lim.acquire("k", 3);
    mock.timers.tick(sec(1));
    assert.ok(!lim.allow("k", 2));
    assert.ok(lim.allow("k", 1));
  });
  it("allow agrees with acquire", () => {
    const a = new RateLimiter(1, 5);
    const b = new RateLimiter(1, 5);
    for (let i = 0; i < 7; i++) assert.equal(a.allow("k"), b.acquire("k").allowed);
  });
  for (const cost of [1, 2, 3, 4, 5]) {
    it(`takes ${cost} tokens for cost ${cost}`, () => {
      const d = new RateLimiter(1, 5).acquire("k", cost);
      assert.ok(d.allowed);
      assert.equal(d.remaining, 5 - cost);
    });
  }
  for (const cost of [0, -1]) {
    it(`rejects cost ${cost}`, () => {
      assert.throws(() => new RateLimiter(1, 5).acquire("k", cost), RangeError);
    });
  }
  it("refuses a cost above what remains, whole", () => {
    const lim = new RateLimiter(1, 5);
    lim.acquire("k", 3);
    const d = lim.acquire("k", 3);
    assert.ok(!d.allowed);
    assert.equal(d.remaining, 2);
    assert.ok(lim.acquire("k", 2).allowed);
  });
});

describe("refilling over time", () => {
  it("refills at the rate", () => {
    const lim = new RateLimiter(2, 5);
    drain(lim, "k");
    mock.timers.tick(sec(1));
    assert.equal(drain(lim, "k"), 2);
  });
  it("caps the refill at burst", () => {
    const lim = new RateLimiter(1, 5);
    drain(lim, "k");
    mock.timers.tick(sec(1000));
    assert.equal(drain(lim, "k"), 5);
  });
  it("doesn't let a partial token through", () => {
    const lim = new RateLimiter(1, 5);
    drain(lim, "k");
    mock.timers.tick(sec(0.5));
    const d = lim.acquire("k");
    assert.ok(!d.allowed);
    near(d.retryAfterMs, 500);
  });
  for (const rate of [1, 3, 7]) {
    it(`lets the caller in after waiting retryAfterMs (rate ${rate})`, () => {
      const lim = new RateLimiter(rate, 2);
      drain(lim, "k");
      mock.timers.tick(lim.acquire("k").retryAfterMs);
      assert.ok(lim.allow("k"));
    });
  }
  it("doesn't refill when no time passes", () => {
    const lim = new RateLimiter(1, 5);
    drain(lim, "k");
    assert.ok(!lim.allow("k"));
    assert.ok(!lim.allow("k"));
  });
  const after: [number, number][] = [
    [0, 0],
    [1, 1],
    [2.5, 2],
    [5, 5],
    [60, 5],
  ];
  for (const [elapsed, allowed] of after) {
    it(`allows ${allowed} after ${elapsed}s`, () => {
      const lim = new RateLimiter(1, 5);
      drain(lim, "k");
      mock.timers.tick(sec(elapsed));
      assert.equal(drain(lim, "k"), allowed);
    });
  }
  it("accumulates refill across calls", () => {
    const lim = new RateLimiter(1, 5);
    drain(lim, "k");
    for (let i = 0; i < 4; i++) {
      mock.timers.tick(sec(0.25));
      lim.allow("other");
    }
    assert.ok(lim.allow("k"));
    assert.ok(!lim.allow("k"));
  });
  it("copes with large clock values", () => {
    mock.timers.reset();
    freezeTime(1.7e12);
    const lim = new RateLimiter(1, 2);
    drain(lim, "k");
    mock.timers.tick(sec(1));
    assert.ok(lim.allow("k"));
  });
});

describe("keys", () => {
  it("keeps keys independent", () => {
    const lim = new RateLimiter(1, 5);
    drain(lim, "a");
    assert.equal(drain(lim, "b"), 5);
  });
  it("tracks each key", () => {
    const lim = new RateLimiter(1, 5);
    for (const k of ["a", "b", "c"]) lim.allow(k);
    assert.equal(lim.size, 3);
  });
  it("reset restores a full bucket", () => {
    const lim = new RateLimiter(1, 5);
    drain(lim, "k");
    lim.reset("k");
    assert.equal(drain(lim, "k"), 5);
  });
  it("reset only affects that key", () => {
    const lim = new RateLimiter(1, 5);
    drain(lim, "a");
    drain(lim, "b");
    lim.reset("a");
    assert.ok(lim.allow("a"));
    assert.ok(!lim.allow("b"));
  });
  it("reset stops tracking the key", () => {
    const lim = new RateLimiter(1, 5);
    lim.allow("a");
    lim.allow("b");
    lim.reset("a");
    assert.equal(lim.size, 1);
  });
});

describe("peek", () => {
  it("shows a new key as full", () => {
    assert.equal(new RateLimiter(1, 5).peek("k"), 5);
  });
  it("doesn't consume", () => {
    const lim = new RateLimiter(1, 5);
    for (let i = 0; i < 10; i++) lim.peek("k");
    assert.equal(drain(lim, "k"), 5);
  });
  it("shows what's left after spending", () => {
    const lim = new RateLimiter(1, 5);
    lim.acquire("k", 2);
    assert.equal(lim.peek("k"), 3);
  });
  it("sees the refill", () => {
    const lim = new RateLimiter(1, 5);
    drain(lim, "k");
    mock.timers.tick(sec(3));
    assert.equal(lim.peek("k"), 3);
  });
});

describe("memory bound", () => {
  it("never tracks more than maxKeys", () => {
    const lim = new RateLimiter(1, 5, { maxKeys: 3 });
    for (let i = 0; i < 10; i++) lim.allow(`k${i}`);
    assert.equal(lim.size, 3);
  });
  it("starts a dropped key full", () => {
    const lim = new RateLimiter(1, 2, { maxKeys: 2 });
    drain(lim, "a");
    lim.allow("b");
    lim.allow("c");
    assert.equal(drain(lim, "a"), 2);
  });
  it("keeps the newest key", () => {
    const lim = new RateLimiter(1, 2, { maxKeys: 2 });
    lim.allow("a");
    lim.allow("b");
    drain(lim, "c");
    assert.ok(!lim.allow("c"));
  });
});

describe("decisions", () => {
  it("are frozen", () => {
    assert.ok(Object.isFrozen(new RateLimiter(1, 5).acquire("k")));
  });
  it("compare by value", () => {
    assert.deepEqual(new RateLimiter(1, 5).acquire("k"), { allowed: true, remaining: 4, retryAfterMs: 0 });
  });
  it("buckets hold float tokens", () => {
    const lim = new RateLimiter(1, 5);
    lim.acquire("k", 2);
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    assert.equal((lim as any).buckets.get("k").tokens, 3);
  });
});
