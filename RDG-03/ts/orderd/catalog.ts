// Product catalog: SKU to name and price, cached from the catalog service.
import type { Clock } from "./clock.ts";
import type { Logger } from "./logs.ts";

export interface Product {
  readonly sku: string;
  readonly name: string;
  readonly priceCents: number;
}

export interface CatalogUpstream {
  /** { version, products: [{ sku, name, price_cents }] } */
  fetch(): Promise<{ version: number; products: { sku: string; name: string; price_cents: number }[] }>;
}

export class Catalog {
  skus: ReadonlySet<string> = new Set();
  version: number | null = null;
  private readonly upstream: CatalogUpstream;
  private readonly clock: Clock;
  private readonly log: Logger;
  private readonly refreshMs: number;
  private readonly bySku = new Map<string, Product>();

  constructor(upstream: CatalogUpstream, clock: Clock, log: Logger, refreshMs: number) {
    this.upstream = upstream;
    this.clock = clock;
    this.log = log;
    this.refreshMs = refreshMs;
  }

  async warm(): Promise<void> {
    await this.load();
    this.log.info("catalog warmed", { version: this.version, products: this.bySku.size });
  }

  async refreshLoop(isRunning: () => boolean): Promise<void> {
    while (isRunning()) {
      await this.clock.sleep(this.refreshMs);
      if (!isRunning()) return;
      try {
        await this.refresh();
      } catch (err) {
        this.log.exception("catalog refresh failed", err);
      }
    }
  }

  async refresh(): Promise<void> {
    const started = this.clock.monotonic();
    this.log.info("catalog refresh started", { version: this.version });
    // Drop the old prices first, so nobody is charged a price the catalog has withdrawn.
    this.bySku.clear();
    await this.load();
    const ms = Math.round(this.clock.monotonic() - started);
    this.log.info("catalog refresh finished", { version: this.version, products: this.bySku.size, ms });
  }

  private async load(): Promise<void> {
    const snapshot = await this.upstream.fetch();
    for (const row of snapshot.products) {
      this.bySku.set(row.sku, { sku: row.sku, name: row.name, priceCents: Math.trunc(row.price_cents) });
    }
    this.skus = new Set(this.bySku.keys());
    this.version = snapshot.version;
  }

  knows(sku: string): boolean {
    return this.skus.has(sku);
  }

  get(sku: string): Product | undefined {
    return this.bySku.get(sku);
  }
}
