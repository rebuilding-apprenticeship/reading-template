// Time, in one place, so tests and the devkit can control it. All values are milliseconds.

export interface Clock {
  /** Wall-clock time, ms since the epoch. Used for timestamps only. */
  now(): number;
  /** Ms from an arbitrary start. Used for durations and deadlines. */
  monotonic(): number;
  sleep(ms: number): Promise<void>;
}

export class RealClock implements Clock {
  now(): number {
    return Date.now();
  }
  monotonic(): number {
    return performance.now();
  }
  sleep(ms: number): Promise<void> {
    return new Promise((resolve) => setTimeout(resolve, ms));
  }
}

export class TimeoutError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "TimeoutError";
  }
}

/** Resolve with `work`, or reject with TimeoutError if `timeoutMs` passes first on `clock`. */
export async function withTimeout<T>(clock: Clock, work: Promise<T>, timeoutMs: number): Promise<T> {
  let timedOut = false;
  const timer = clock.sleep(timeoutMs).then(() => {
    timedOut = true;
  });
  const result = await Promise.race([work, timer]);
  if (timedOut) throw new TimeoutError(`timed out after ${timeoutMs / 1000}s`);
  return result as T;
}
