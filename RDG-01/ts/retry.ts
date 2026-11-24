/**
 * Retry a flaky operation with capped exponential backoff and full jitter.
 *
 * Used by the HTTP and queue clients. Callers pass `sleep`, `now` and `random`
 * only in tests. All durations are in milliseconds.
 */

export interface RetryOptions {
  attempts?: number;
  baseDelayMs?: number;
  maxDelayMs?: number;
  deadlineMs?: number;
  retryOn?: (err: unknown) => boolean;
  onRetry?: (attempt: number, err: unknown, delayMs: number) => void;
  sleep?: (ms: number) => Promise<void>;
  now?: () => number;
  random?: () => number;
}

// Errors that usually mean "try again": the network blipped, the peer was busy.
const TRANSIENT_CODES = new Set(["ETIMEDOUT", "ECONNRESET", "ECONNREFUSED", "EPIPE"]);

export function isTransient(err: unknown): boolean {
  if (!(err instanceof Error)) return false;
  const code = (err as { code?: unknown }).code;
  return err.name === "TimeoutError" || (typeof code === "string" && TRANSIENT_CODES.has(code));
}

const realSleep = (ms: number) => new Promise<void>((resolve) => setTimeout(resolve, ms));

/**
 * Call `op` until it succeeds, retrying up to `attempts` times on transient errors.
 *
 * Waits between tries grow exponentially from `baseDelayMs`, are capped at
 * `maxDelayMs`, and are randomised so that many clients don't retry in step. If
 * `deadlineMs` is given, gives up once it has passed. An error with
 * `retryable = false` is never retried.
 */
export async function retry<T>(op: () => Promise<T> | T, options: RetryOptions = {}): Promise<T> {
  const {
    attempts = 4,
    baseDelayMs = 200,
    maxDelayMs = 5000,
    deadlineMs,
    retryOn = isTransient,
    onRetry,
    sleep = realSleep,
    now = () => performance.now(),
    random = Math.random,
  } = options;
  if (attempts < 1) throw new RangeError("attempts must be at least 1");
  const started = now();
  for (let attempt = 0; attempt < attempts; attempt++) {
    try {
      return await op();
    } catch (err) {
      if (!retryOn(err)) throw err;
      if ((err as { retryable?: unknown }).retryable === false) throw err;
      if (attempt === attempts - 1) throw err;
      const delay = Math.min(maxDelayMs, baseDelayMs * 2 ** attempt) * random();
      if (deadlineMs !== undefined && now() - started + delay > deadlineMs) throw err;
      if (onRetry) onRetry(attempt + 1, err, delay);
      await sleep(delay);
    }
  }
  throw new Error("unreachable");
}
