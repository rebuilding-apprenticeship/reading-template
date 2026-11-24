import { mock } from "node:test";
import { RateLimiter } from "./subject.ts";

/**
 * Freeze Date.now() at an arbitrary non-zero time. Move it with mock.timers.tick(ms).
 * Call mock.timers.reset() afterwards (the afterEach in each file does this).
 */
export function freezeTime(start = 1_000_000): void {
  mock.timers.enable({ apis: ["Date"], now: start });
}

/** Seconds to milliseconds, for readability: tick(sec(2.5)). */
export const sec = (s: number) => s * 1000;

/** Spend tokens one at a time until refused. Returns how many were allowed. */
export function drain(limiter: InstanceType<typeof RateLimiter>, key: string): number {
  let n = 0;
  while (limiter.allow(key)) {
    n++;
    if (n > 10_000) throw new Error("bucket never ran dry");
  }
  return n;
}
