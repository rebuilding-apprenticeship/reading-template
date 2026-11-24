/**
 * A fake CRM customer API for tests and experiments. Not part of the generated code.
 *
 * It behaves like the real CRM as its API documentation describes it (see ../README.md):
 *
 * - `GET /v2/customers?page=&per_page=&updated_since=` returns customers whose `updated_at`
 *   is at or after `updated_since`, ordered by `updated_at` then id, 1-based pages, with
 *   `total_pages`.
 * - Every timestamp, in and out, is UTC, formatted `YYYY-MM-DDTHH:MM:SS` with no offset.
 *
 * Fault modes you can switch on:
 *
 * - `failNext(n, status = 503, retryAfter?)`: the next n requests fail with that status (and a
 *   `Retry-After` header in seconds, if given). 429 is the CRM's rate-limit answer.
 * - `latency`: a function returning milliseconds per request; the fake awaits `sleep` with it.
 * - `beforeRequest`: a hook called with (fake, params) before each request is answered. Use it to
 *   change records between pages, which makes pages shift and overlap, as they do on the real
 *   CRM when customers are edited during a sync.
 *
 * `requests` records the params of every request, in order, and `statusLog` what was answered.
 */

export interface FakeResponse {
  status: number;
  headers: Record<string, string>;
  body: unknown;
}

export interface FakeCustomer {
  id: string;
  name: string;
  email: string;
  updated_at: string;
}

type Params = Record<string, string | number>;

/** Milliseconds since the epoch → the CRM's UTC format. */
export function utc(epochMs: number): string {
  return new Date(Math.floor(epochMs / 1000) * 1000).toISOString().slice(0, 19);
}

const FORMAT = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}$/;

export interface FakeCrmOptions {
  clock?: () => number; // milliseconds
  maxPerPage?: number;
  latency?: () => number;
  sleep?: (ms: number) => Promise<void>;
  beforeRequest?: (fake: FakeCrm, params: Params) => void;
}

export class FakeCrm {
  readonly clock: () => number;
  readonly maxPerPage: number;
  latency: () => number;
  sleep: (ms: number) => Promise<void>;
  beforeRequest: ((fake: FakeCrm, params: Params) => void) | undefined;
  customers = new Map<string, FakeCustomer>();
  requests: Params[] = [];
  statusLog: number[] = [];
  private faults: Array<[number, number | undefined]> = [];

  constructor(options: FakeCrmOptions = {}) {
    this.clock = options.clock ?? Date.now;
    this.maxPerPage = options.maxPerPage ?? 100;
    this.latency = options.latency ?? (() => 0);
    this.sleep = options.sleep ?? (async () => {});
    this.beforeRequest = options.beforeRequest;
  }

  // --- data ------------------------------------------------------------------------------------

  /** Create or edit a customer. Its updated_at becomes `at` (default: the fake's clock). */
  put(id: string, fields: { name?: string; email?: string; at?: number } = {}): void {
    const old = this.customers.get(id);
    this.customers.set(id, {
      id,
      name: fields.name ?? old?.name ?? `Customer ${id}`,
      email: fields.email ?? old?.email ?? `${id}@example.com`,
      updated_at: utc(fields.at ?? this.clock()),
    });
  }

  /** Create n customers c0001… with updated_at one `stepMs` apart, ending at `at` (default: now). */
  seed(n: number, at?: number, stepMs = 1000): void {
    const end = at ?? this.clock();
    for (let i = 0; i < n; i++) this.put(`c${String(i + 1).padStart(4, "0")}`, { at: end - (n - 1 - i) * stepMs });
  }

  // --- faults ----------------------------------------------------------------------------------

  failNext(n: number, status = 503, retryAfter?: number): void {
    for (let i = 0; i < n; i++) this.faults.push([status, retryAfter]);
  }

  // --- the API ---------------------------------------------------------------------------------

  async get(path: string, params: Params): Promise<FakeResponse> {
    this.requests.push({ ...params });
    await this.sleep(this.latency());
    this.beforeRequest?.(this, { ...params });
    const fault = this.faults.shift();
    if (fault) {
      const [status, retryAfter] = fault;
      this.statusLog.push(status);
      const headers: Record<string, string> = retryAfter !== undefined ? { "retry-after": String(Math.floor(retryAfter)) } : {};
      return { status, headers, body: { error: status >= 500 ? "unavailable" : "rate limited" } };
    }
    if (path !== "/v2/customers") {
      this.statusLog.push(404);
      return { status: 404, headers: {}, body: { error: "not found" } };
    }
    const page = Number(params.page ?? 1);
    const perPage = Number(params.per_page ?? 50);
    const since = params.updated_since === undefined ? undefined : String(params.updated_since);
    if (!Number.isInteger(page) || !Number.isInteger(perPage) || page < 1 || perPage < 1 || perPage > this.maxPerPage
        || (since !== undefined && !FORMAT.test(since))) {
      this.statusLog.push(400);
      return { status: 400, headers: {}, body: { error: "bad request" } };
    }
    let rows = [...this.customers.values()].sort((a, b) =>
      a.updated_at < b.updated_at ? -1 : a.updated_at > b.updated_at ? 1 : a.id < b.id ? -1 : a.id > b.id ? 1 : 0);
    if (since !== undefined) rows = rows.filter((c) => c.updated_at >= since);
    const totalPages = Math.max(1, Math.ceil(rows.length / perPage));
    const chunk = rows.slice((page - 1) * perPage, page * perPage).map((c) => ({ ...c }));
    this.statusLog.push(200);
    return { status: 200, headers: {}, body: { data: chunk, page, per_page: perPage, total_pages: totalPages } };
  }
}
