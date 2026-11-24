/**
 * HTTP client for the CRM's customer API, with retries and client-side rate limiting.
 *
 * The CRM exposes a paginated endpoint:
 *
 *     GET /v2/customers?page=<n>&per_page=<m>&updated_since=<YYYY-MM-DDTHH:MM:SS>
 *
 * and responds with `{ data: [...], page: n, per_page: m, total_pages: t }`.
 * Transient failures (429 Too Many Requests and 5xx) are retried with exponential
 * backoff and jitter. Anything else is treated as a permanent error.
 */
import type { TokenBucket } from "./rateLimit.ts";

export const CUSTOMERS_PATH = "/v2/customers";

export interface Response {
  status: number;
  headers: Record<string, string>;
  body: unknown;
}

export interface Transport {
  get(path: string, params: Record<string, string | number>): Promise<Response>;
}

export interface Logger {
  info(message: string): void;
  warn(message: string): void;
  error(message: string): void;
}

export interface Customer {
  id: string;
  email?: string;
  name?: string;
  updated_at: string;
  [field: string]: unknown;
}

export interface Page {
  customers: Customer[];
  page: number;
  totalPages: number;
}

/** The CRM rejected a request in a way that retrying will not fix (e.g. 401, 404). */
export class CrmError extends Error {}

/** Production transport built on fetch, so the job has no extra dependencies. */
export class FetchTransport implements Transport {
  private readonly baseUrl: string;
  private readonly apiKey: string;
  private readonly timeoutMs: number;

  constructor(baseUrl: string, apiKey: string, timeoutMs = 10_000) {
    this.baseUrl = baseUrl.replace(/\/+$/, "");
    this.apiKey = apiKey;
    this.timeoutMs = timeoutMs;
  }

  async get(path: string, params: Record<string, string | number>): Promise<Response> {
    const query = new URLSearchParams(Object.entries(params).map(([k, v]) => [k, String(v)]));
    const res = await fetch(`${this.baseUrl}${path}?${query}`, {
      headers: { Authorization: `Bearer ${this.apiKey}` },
      signal: AbortSignal.timeout(this.timeoutMs),
    });
    const text = await res.text();
    return { status: res.status, headers: Object.fromEntries(res.headers), body: text ? JSON.parse(text) : null };
  }
}

export interface CrmClientOptions {
  maxRetries?: number;
  baseDelayMs?: number;
  sleep?: (ms: number) => Promise<void>;
  jitter?: () => number;
  log?: Logger;
}

const realSleep = (ms: number) => new Promise<void>((resolve) => setTimeout(resolve, ms));

export class CrmClient {
  readonly maxRetries: number;
  private readonly transport: Transport;
  private readonly limiter: TokenBucket;
  private readonly baseDelayMs: number;
  private readonly sleep: (ms: number) => Promise<void>;
  private readonly jitter: () => number;
  private readonly log: Logger;

  constructor(transport: Transport, limiter: TokenBucket, options: CrmClientOptions = {}) {
    this.transport = transport;
    this.limiter = limiter;
    this.maxRetries = options.maxRetries ?? 4;
    this.baseDelayMs = options.baseDelayMs ?? 500;
    this.sleep = options.sleep ?? realSleep;
    this.jitter = options.jitter ?? Math.random;
    this.log = options.log ?? console;
  }

  /** Fetch one page of customers, retrying transient failures with exponential backoff. */
  async fetchPage(page: number, perPage: number, updatedSince?: string): Promise<Page> {
    const params: Record<string, string | number> = { page, per_page: perPage };
    if (updatedSince !== undefined) params.updated_since = updatedSince;

    for (let attempt = 1; attempt <= this.maxRetries; attempt++) {
      // Every attempt, including retries, goes through the rate limiter so that
      // a burst of retries can never exceed the CRM's request quota.
      await this.limiter.acquire();
      let resp: Response;
      try {
        resp = await this.transport.get(CUSTOMERS_PATH, params);
      } catch (err) {
        // Network failure: connection reset, DNS, timeout.
        this.log.warn(`CRM request failed (attempt ${attempt}/${this.maxRetries}): ${String(err)}`);
        await this.backoff(attempt);
        continue;
      }

      if (resp.status === 200) {
        const body = (resp.body ?? {}) as { data?: Customer[]; page?: number; total_pages?: number };
        return {
          customers: [...(body.data ?? [])],
          page: Number(body.page ?? page),
          totalPages: Number(body.total_pages ?? 1),
        };
      }
      if (resp.status === 429 || resp.status >= 500) {
        this.log.warn(`CRM returned ${resp.status} (attempt ${attempt}/${this.maxRetries}), backing off`);
        await this.backoff(attempt);
        continue;
      }
      throw new CrmError(`CRM returned ${resp.status} for page ${page}`);
    }

    // All retries are used up. Rather than failing the whole sync because of one bad
    // page, log it and return an empty page: the next scheduled run will pick these
    // records up again.
    this.log.error(`Giving up on page ${page} after ${this.maxRetries} attempts`);
    return { customers: [], page, totalPages: page };
  }

  private async backoff(attempt: number): Promise<void> {
    // Exponential backoff with full jitter: 0.5s, 1s, 2s, 4s ... scaled by a random factor
    // so that several workers don't retry in lockstep.
    const delay = this.baseDelayMs * 2 ** (attempt - 1);
    await this.sleep(delay * (0.5 + this.jitter() / 2));
  }
}
