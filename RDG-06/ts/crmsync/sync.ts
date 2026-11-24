/** Incremental customer sync: fetch everything changed since the last run and upsert it. */
import type { CrmClient, Logger, Page } from "./client.ts";
import type { CustomerStore } from "./store.ts";

const pad = (n: number) => String(n).padStart(2, "0");

/**
 * Format a timestamp (milliseconds since the epoch) the way the CRM's `updated_since`
 * filter expects. The CRM documents its timestamps as UTC with second precision and no
 * offset, e.g. `2026-11-16T09:30:00`. `toISOString()` would add milliseconds and a `Z`,
 * which the CRM rejects, so the string is built from its parts.
 */
export function formatCrmTimestamp(epochMs: number): string {
  const d = new Date(epochMs);
  return (
    `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}` +
    `T${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`
  );
}

export interface SyncResult {
  pages: number;
  customers: number;
  watermark: string;
}

export interface CustomerSyncOptions {
  perPage?: number;
  clock?: () => number; // milliseconds
  log?: Logger;
}

/** One sync run. Safe to run repeatedly: records are upserted by CRM id. */
export class CustomerSync {
  private readonly client: CrmClient;
  private readonly store: CustomerStore;
  private readonly perPage: number;
  private readonly clock: () => number;
  private readonly log: Logger;

  constructor(client: CrmClient, store: CustomerStore, options: CustomerSyncOptions = {}) {
    this.client = client;
    this.store = store;
    this.perPage = options.perPage ?? 100;
    this.clock = options.clock ?? Date.now;
    this.log = options.log ?? console;
  }

  async run(): Promise<SyncResult> {
    // Capture the start time *before* fetching anything. Using it as the next
    // watermark means records that change while we are paging are fetched again
    // on the next run instead of being missed.
    const startedAt = this.clock();
    const since = this.store.getWatermark();
    this.log.info(`Starting customer sync (updated_since=${since ?? "beginning"})`);

    const first = await this.client.fetchPage(1, this.perPage, since);
    let synced = this.apply(first);
    let pages = 1;

    // Fetch the remaining pages, if any.
    for (let page = 2; page < first.totalPages; page++) {
      synced += this.apply(await this.client.fetchPage(page, this.perPage, since));
      pages++;
    }

    const watermark = formatCrmTimestamp(startedAt);
    this.store.setWatermark(watermark);
    this.log.info(`Customer sync finished: ${synced} customers in ${pages} pages, watermark=${watermark}`);
    return { pages, customers: synced, watermark };
  }

  private apply(page: Page): number {
    const valid = page.customers.filter((c) => c.id && c.updated_at);
    if (valid.length !== page.customers.length) {
      this.log.warn(`Skipped ${page.customers.length - valid.length} customers without an id or updated_at on page ${page.page}`);
    }
    return this.store.upsertMany(valid);
  }
}
