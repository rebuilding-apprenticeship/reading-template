/** A token bucket used to stay under the CRM's request quota. */

export interface TokenBucketOptions {
  clock?: () => number; // milliseconds
  sleep?: (ms: number) => Promise<void>;
}

/**
 * Allows `ratePerSecond` requests per second on average, with bursts of up to `capacity`.
 * `acquire()` resolves when a token is available. The bucket starts full.
 */
export class TokenBucket {
  private readonly ratePerMs: number;
  private readonly capacity: number;
  private readonly clock: () => number;
  private readonly sleep: (ms: number) => Promise<void>;
  private tokens: number;
  private updated: number;

  constructor(ratePerSecond: number, capacity: number, options: TokenBucketOptions = {}) {
    if (ratePerSecond <= 0 || capacity < 1) throw new RangeError("rate must be positive and capacity at least 1");
    this.ratePerMs = ratePerSecond / 1000;
    this.capacity = capacity;
    this.tokens = capacity;
    this.clock = options.clock ?? Date.now;
    this.sleep = options.sleep ?? ((ms) => new Promise((resolve) => setTimeout(resolve, ms)));
    this.updated = this.clock();
  }

  async acquire(): Promise<void> {
    for (;;) {
      const now = this.clock();
      this.tokens = Math.min(this.capacity, this.tokens + (now - this.updated) * this.ratePerMs);
      this.updated = now;
      if (this.tokens >= 1) {
        this.tokens -= 1;
        return;
      }
      // Wait just long enough for one token to refill, then check again.
      await this.sleep((1 - this.tokens) / this.ratePerMs);
    }
  }
}
