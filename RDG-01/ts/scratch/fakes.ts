/** Test doubles for the retry cases: an operation that fails on cue, a fake sleep, a fake clock. */

export class FakeClock {
  now: number;
  constructor(start = 0) {
    this.now = start;
  }
  read = (): number => this.now;
}

/** Each call takes the next outcome: an Error is thrown, anything else is returned. */
export class FlakyOp<T> {
  calls = 0;
  private readonly outcomes: unknown[];
  private readonly clock?: FakeClock;
  private readonly takesMs: number;
  /** `takesMs`: how long each call "takes" on the fake clock. */
  constructor(outcomes: unknown[], clock?: FakeClock, takesMs = 0) {
    this.outcomes = [...outcomes];
    this.clock = clock;
    this.takesMs = takesMs;
  }
  call = async (): Promise<T> => {
    this.calls++;
    if (this.clock) this.clock.now += this.takesMs;
    const outcome = this.outcomes.length ? this.outcomes.shift() : new Error("FlakyOp ran out of outcomes");
    if (outcome instanceof Error) throw outcome;
    return outcome as T;
  };
}

/** Records each requested delay and moves the fake clock forward by it, if given one. */
export class FakeSleep {
  delays: number[] = [];
  private readonly clock?: FakeClock;
  constructor(clock?: FakeClock) {
    this.clock = clock;
  }
  sleep = async (ms: number): Promise<void> => {
    this.delays.push(Math.round(ms * 1000) / 1000);
    if (this.clock) this.clock.now += ms;
  };
}

/** An Error with a Node-style `code`, like the ones net and http raise. */
export function sysError(code: string, message = code): Error {
  return Object.assign(new Error(message), { code });
}

/** An Error whose name is "TimeoutError", like AbortSignal.timeout() produces. */
export function timeoutError(message = "timed out"): Error {
  const err = new Error(message);
  err.name = "TimeoutError";
  return err;
}
