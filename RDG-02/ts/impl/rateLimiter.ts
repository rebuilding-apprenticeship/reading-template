/**
 * Per-key token-bucket rate limiting.
 *
 * Each key (a client id, an API token, an IP) gets a bucket that holds up to
 * `burst` tokens and refills continuously at `rate` tokens per second. A request
 * costs tokens; if the bucket doesn't hold enough, the request is refused and told
 * how long to wait.
 *
 * Buckets are created lazily on first use and refilled lazily on access, so an idle
 * key costs nothing but its memory. At most `maxKeys` buckets are kept; beyond that
 * the least recently used bucket is dropped (a dropped key starts full again).
 */

export interface Decision {
  readonly allowed: boolean;
  /** Whole tokens left in the bucket after this decision. */
  readonly remaining: number;
  /** Milliseconds until `cost` tokens will be available. 0 when allowed. */
  readonly retryAfterMs: number;
}

export interface RateLimiterOptions {
  /** Current time in milliseconds. Defaults to Date.now(). */
  now?: () => number;
  maxKeys?: number;
}

interface Bucket {
  tokens: number;
  updated: number;
}

// Tolerance for float error when the caller waits exactly `retryAfterMs`.
const EPSILON = 1e-9;

const decision = (allowed: boolean, remaining: number, retryAfterMs: number): Decision =>
  Object.freeze({ allowed, remaining, retryAfterMs });

export class RateLimiter {
  readonly rate: number;
  readonly burst: number;
  private readonly now: () => number;
  private readonly maxKeys: number;
  private readonly buckets = new Map<string, Bucket>();

  constructor(rate: number, burst: number, options: RateLimiterOptions = {}) {
    if (!(rate > 0)) throw new RangeError(`rate must be positive, got ${rate}`);
    if (!(burst >= 1)) throw new RangeError(`burst must be at least 1, got ${burst}`);
    const maxKeys = options.maxKeys ?? 10_000;
    if (!(maxKeys >= 1)) throw new RangeError(`maxKeys must be at least 1, got ${maxKeys}`);
    this.rate = rate;
    this.burst = burst;
    this.now = options.now ?? (() => Date.now());
    this.maxKeys = maxKeys;
  }

  /** Number of keys currently tracked. */
  get size(): number {
    return this.buckets.size;
  }

  /** Take `cost` tokens from `key`'s bucket if it holds that many. */
  acquire(key: string, cost = 1): Decision {
    if (!(cost >= 1)) throw new RangeError(`cost must be at least 1, got ${cost}`);
    const bucket = this.bucket(key);
    if (cost > this.burst) {
      // Can never succeed, however long the caller waits.
      return decision(false, Math.floor(bucket.tokens), Infinity);
    }
    if (bucket.tokens + EPSILON >= cost) {
      bucket.tokens = Math.max(0, bucket.tokens - cost);
      return decision(true, Math.floor(bucket.tokens), 0);
    }
    const waitMs = ((cost - bucket.tokens) / this.rate) * 1000;
    return decision(false, Math.floor(bucket.tokens), waitMs);
  }

  allow(key: string, cost = 1): boolean {
    return this.acquire(key, cost).allowed;
  }

  /** Whole tokens `key` could spend right now. Doesn't consume or track anything. */
  peek(key: string): number {
    const bucket = this.buckets.get(key);
    if (bucket === undefined) return this.burst;
    this.refill(bucket);
    return Math.floor(bucket.tokens);
  }

  /** Forget `key`: its next request sees a full bucket. */
  reset(key: string): void {
    this.buckets.delete(key);
  }

  private bucket(key: string): Bucket {
    let bucket = this.buckets.get(key);
    if (bucket === undefined) {
      bucket = { tokens: this.burst, updated: this.now() };
      this.buckets.set(key, bucket);
      if (this.buckets.size > this.maxKeys) {
        const oldest = this.buckets.keys().next().value as string;
        this.buckets.delete(oldest);
      }
    } else {
      // Re-insert so Map order tracks recency: the first key is the least recently used.
      this.buckets.delete(key);
      this.buckets.set(key, bucket);
      this.refill(bucket);
    }
    return bucket;
  }

  private refill(bucket: Bucket): void {
    const now = this.now();
    const elapsedMs = Math.max(0, now - bucket.updated);
    bucket.tokens = Math.min(this.burst, bucket.tokens + (elapsedMs / 1000) * this.rate);
    bucket.updated = now;
  }
}
