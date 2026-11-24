// Wiring: build the components, start them in order, drain them on shutdown.
import { join } from "node:path";
import { Api } from "./api.ts";
import { Catalog, type CatalogUpstream } from "./catalog.ts";
import type { Clock } from "./clock.ts";
import { type Config, load } from "./config.ts";
import { Logger } from "./logs.ts";
import { type Gateway, PaymentsClient } from "./payments.ts";
import { Spool } from "./spool.ts";
import { type Database, OrderStore } from "./store.ts";
import { Worker } from "./worker.ts";

export interface Metrics {
  connect(addr: string): Promise<void>;
}

export interface AppDeps {
  host: string;
  version: string;
  clock: Clock;
  sink: (line: string) => void;
  db: Database;
  gateway: Gateway;
  catalogUpstream: CatalogUpstream;
  metrics: Metrics;
  newId?: () => string;
}

export class App {
  readonly log: Logger;
  readonly config: Config;
  readonly spool: Spool;
  readonly catalog: Catalog;
  readonly store: OrderStore;
  readonly api: Api;
  readonly workers: Worker[];
  private readonly metrics: Metrics;
  private running = false;
  private workerRuns: Promise<void>[] = [];

  constructor(env: Record<string, string | undefined>, deps: AppDeps) {
    const { clock } = deps;
    this.log = new Logger(deps.host, "main", clock, deps.sink);
    const cfg = (this.config = load(env, deps.host, deps.version, this.log.child("config")));
    this.metrics = deps.metrics;
    this.spool = new Spool(join(cfg.dataDir, "spool.jsonl"), clock, this.log.child("spool"), {
      visibilityTimeoutMs: cfg.visibilityTimeoutMs,
      blockBytes: cfg.spoolBlockBytes,
      flushMs: cfg.spoolFlushMs,
    });
    this.catalog = new Catalog(deps.catalogUpstream, clock, this.log.child("catalog"), cfg.catalogRefreshMs);
    this.store = new OrderStore(deps.db, clock, this.log.child("store"));
    const payments = new PaymentsClient(deps.gateway, clock, this.log.child("payments"), {
      timeoutMs: cfg.paymentsTimeoutMs,
      retries: cfg.paymentsRetries,
      newId: deps.newId,
    });
    this.api = new Api(this.catalog, this.store, this.spool, clock, this.log.child("api"));
    this.workers = Array.from(
      { length: cfg.workers },
      (_, i) => new Worker(`w${i + 1}`, this.spool, this.store, payments, clock, this.log.child("worker")),
    );
  }

  async start(): Promise<void> {
    this.log.info("starting orderd", { version: this.config.version, workers: this.config.workers });
    try {
      await this.metrics.connect(this.config.statsdAddr);
    } catch (err) {
      this.log.error("metrics: cannot connect to statsd", { addr: this.config.statsdAddr, error: (err as Error).message });
    }
    let pending: number;
    try {
      pending = this.spool.restore();
      await this.catalog.warm();
    } catch (err) {
      this.log.exception("startup failed", err);
      throw err;
    }
    this.running = true;
    const isRunning = () => this.running;
    void this.spool.flushLoop(isRunning);
    void this.catalog.refreshLoop(isRunning);
    this.workerRuns = this.workers.map((w) => w.run());
    this.log.info("ready", { pending_jobs: pending, catalog_version: this.catalog.version });
  }

  /** SIGTERM: stop taking requests, let workers finish their current job, flush the spool. */
  async shutdown(): Promise<void> {
    this.api.accepting = false;
    this.running = false; // background loops stop at their next wake-up
    const busy = this.workers.filter((w) => w.busy).length;
    this.log.info("shutdown requested, draining", { in_flight: busy });
    this.spool.closed = true;
    await Promise.allSettled(this.workerRuns);
    this.spool.close();
    this.log.info("shutdown complete");
  }
}
