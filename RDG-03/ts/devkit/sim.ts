/**
 * devkit: run orderd on your laptop, in-process, on a simulated clock.
 *
 *     import { Sim } from "../devkit/sim.ts";
 *
 *     const sim = new Sim({ logDir: "out", start: "2026-10-12T10:00:00Z", seed: 1 });
 *     const host = sim.host("orders-1");
 *     await sim.run(async () => {
 *       await host.start();
 *       await host.postOrder("alice", [["sku-001", 1]]);
 *       await sim.sleep(60_000);             // 60 simulated seconds, instantly
 *       await host.sigterm(10_000);
 *     });                                      // logs land in out/orders-1.log
 *
 * See RDG-03/README.md for everything the fakes can do.
 */
import { mkdirSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { App } from "../orderd/app.ts";
import type { Clock } from "../orderd/clock.ts";
import { Logger } from "../orderd/logs.ts";
import type { Order } from "../orderd/store.ts";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");

export const parseTime = (text: string): number => Date.parse(text);

/** A small seeded PRNG (mulberry32), so runs are repeatable. */
export class Rng {
  private s: number;
  constructor(seed: number) {
    this.s = seed >>> 0;
  }
  random(): number {
    this.s = (this.s + 0x6d2b79f5) >>> 0;
    let t = this.s;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  }
  uniform(a: number, b: number): number {
    return a + (b - a) * this.random();
  }
  expovariate(rate: number): number {
    return -Math.log(1 - this.random()) / rate;
  }
  choice<T>(items: readonly T[]): T {
    return items[Math.floor(this.random() * items.length)];
  }
  hex(chars: number): string {
    let out = "";
    while (out.length < chars) out += Math.floor(this.random() * 16).toString(16);
    return out;
  }
}

interface Timer {
  when: number;
  seq: number;
  fire: () => void;
}

/** Simulated time. Nothing waits for real: sleeps resolve in time order, instantly. */
export class VirtualClock {
  private readonly start: number;
  private t = 0;
  private seq = 0;
  private readonly timers: Timer[] = [];

  constructor(startEpochMs: number) {
    this.start = startEpochMs;
  }
  now(): number {
    return this.start + this.t;
  }
  monotonic(): number {
    return this.t;
  }
  sleep(ms: number): Promise<void> {
    return new Promise((resolve) => this.schedule(ms, resolve));
  }
  schedule(ms: number, fire: () => void): void {
    const timer = { when: this.t + Math.max(0, ms), seq: ++this.seq, fire };
    // keep sorted by (when, seq); insertion from the end is cheap for mostly-increasing times
    let i = this.timers.length;
    while (i > 0 && (this.timers[i - 1].when > timer.when || (this.timers[i - 1].when === timer.when && this.timers[i - 1].seq > timer.seq))) i--;
    this.timers.splice(i, 0, timer);
  }
  async drive<T>(main: Promise<T>): Promise<T> {
    let settled = false;
    main.then(
      () => (settled = true),
      () => (settled = true),
    );
    for (;;) {
      await new Promise((r) => setImmediate(r)); // let everything that is runnable run
      if (settled) return main;
      const next = this.timers.shift();
      if (next === undefined) throw new Error("simulation stuck: the scenario is waiting on something that never happens");
      this.t = next.when;
      next.fire();
    }
  }
}

/**
 * One run of the orderd process on a host. When it is killed, its timers never fire
 * and calls it has in flight never return, as if the process had vanished.
 */
class ProcessClock implements Clock {
  dead = false;
  private readonly base: VirtualClock;
  private readonly skew: number;
  constructor(base: VirtualClock, skew: number) {
    this.base = base;
    this.skew = skew;
  }
  now(): number {
    return this.base.now() + this.skew;
  }
  monotonic(): number {
    return this.base.monotonic();
  }
  sleep(ms: number): Promise<void> {
    return new Promise((resolve) => this.base.schedule(ms, () => !this.dead && resolve()));
  }
  guard<T>(work: Promise<T>): Promise<T> {
    return new Promise((resolve, reject) =>
      work.then(
        (v) => !this.dead && resolve(v),
        (e) => !this.dead && reject(e),
      ),
    );
  }
}

/** The orders database. `latency()` returns ms per query. */
export class FakeDB {
  latency: () => number;
  private readonly clock: VirtualClock;
  private readonly rows = new Map<string, Order>();
  private readonly counters = new Map<string, number>();
  constructor(clock: VirtualClock, latency: () => number) {
    this.clock = clock;
    this.latency = latency;
  }
  async incr(name: string): Promise<number> {
    await this.clock.sleep(this.latency());
    const n = (this.counters.get(name) ?? 1000) + 1;
    this.counters.set(name, n);
    return n;
  }
  async get(key: string): Promise<Order | undefined> {
    await this.clock.sleep(this.latency());
    const row = this.rows.get(key);
    return row === undefined ? undefined : structuredClone(row);
  }
  async put(key: string, value: Order): Promise<void> {
    await this.clock.sleep(this.latency());
    this.rows.set(key, structuredClone(value));
  }
  order(key: string): Order | undefined {
    return this.rows.get(key);
  }
}

/**
 * The payment gateway. Honours idempotency keys: a repeated key returns the first charge.
 * `latency()` returns ms per call; `status()` the HTTP status to answer with.
 * A charge is made when the request arrives, even if the caller stops waiting.
 */
export class FakeGateway {
  latency: () => number;
  status: () => number = () => 200;
  readonly byKey = new Map<string, string>();
  readonly charges: [string, string, number][] = []; // [chargeId, reference, amount]
  private readonly clock: VirtualClock;
  private readonly rng: Rng;
  constructor(clock: VirtualClock, rng: Rng, latency: () => number) {
    this.clock = clock;
    this.rng = rng;
    this.latency = latency;
  }
  async charge(req: { key: string; amountCents: number; reference: string }) {
    const status = this.status();
    if (status === 200 && !this.byKey.has(req.key)) {
      const id = "ch_" + this.rng.hex(10);
      this.byKey.set(req.key, id);
      this.charges.push([id, req.reference, req.amountCents]);
    }
    await this.clock.sleep(this.latency());
    if (status !== 200) return { status };
    return { status: 200, charge_id: this.byKey.get(req.key) };
  }
}

export interface ProductRow {
  sku: string;
  name: string;
  price_cents: number;
}

/** The catalog service. Edit `products` to change what the next fetch returns. */
export class FakeCatalogUpstream {
  latency: () => number;
  version = 1;
  products: ProductRow[];
  private readonly clock: VirtualClock;
  constructor(clock: VirtualClock, latency: () => number, products?: ProductRow[]) {
    this.clock = clock;
    this.latency = latency;
    this.products = products ?? defaultProducts();
  }
  async fetch() {
    await this.clock.sleep(this.latency());
    return { version: this.version, products: this.products.map((p) => ({ ...p })) };
  }
}

export class FakeMetrics {
  up: boolean;
  constructor(up = false) {
    this.up = up;
  }
  async connect(addr: string): Promise<void> {
    if (!this.up) throw Object.assign(new Error(`connect ECONNREFUSED ${addr}`), { code: "ECONNREFUSED" });
  }
}

export function defaultProducts(n = 240): ProductRow[] {
  const rng = new Rng(7);
  const kinds = ["mug", "tee", "cap", "tote", "sticker", "hoodie", "poster", "socks"];
  return Array.from({ length: n }, (_, i) => ({
    sku: `sku-${String(i + 1).padStart(3, "0")}`,
    name: `${rng.choice(kinds)} ${i + 1}`,
    price_cents: 300 + 50 * Math.floor(rng.random() * 114),
  }));
}

/** One machine running orderd. Logs go to <logDir>/<name>.log. */
export class Host {
  readonly sim: Sim;
  readonly name: string;
  readonly skew: number;
  env: Record<string, string>;
  version: string;
  app: App | null = null;
  readonly logPath: string;
  private proc: ProcessClock | null = null;
  private req = 0;

  constructor(sim: Sim, name: string, skew: number, env: Record<string, string>, version: string) {
    this.sim = sim;
    this.name = name;
    this.skew = skew;
    this.env = { ORDERD_DATA_DIR: join(sim.dataDir, name), ...env };
    this.version = version;
    this.logPath = join(sim.logDir, `${name}.log`);
  }

  /** Start orderd. False if startup failed (the stack trace is in the log). */
  async start(): Promise<boolean> {
    const proc = new ProcessClock(this.sim.clock, this.skew);
    const { db, gateway, catalog, metrics } = this.sim;
    const app = new App(this.env, {
      host: this.name,
      version: this.version,
      clock: proc,
      sink: (line) => !proc.dead && this.sim.write(this.logPath, line),
      db: { incr: (n) => proc.guard(db.incr(n)), get: (k) => proc.guard(db.get(k)), put: (k, v) => proc.guard(db.put(k, v)) },
      gateway: { charge: (r) => proc.guard(gateway.charge(r)) },
      catalogUpstream: { fetch: () => proc.guard(catalog.fetch()) },
      metrics,
      newId: () => this.sim.newId(),
    });
    try {
      await app.start();
    } catch {
      proc.dead = true;
      return false;
    }
    this.app = app;
    this.proc = proc;
    return true;
  }

  async request(method: string, path: string, body: Record<string, unknown> | null = null): Promise<[number, Record<string, unknown>]> {
    if (this.app === null) return [502, { error: "connection refused" }];
    this.req += 1;
    return this.app.api.handle(method, path, body, `${this.name.at(-1)}-${String(this.req).padStart(5, "0")}`);
  }

  postOrder(customer: string, lines: [string, number][]) {
    return this.request("POST", "/orders", { customer, lines: lines.map(([sku, qty]) => ({ sku, qty })) });
  }

  /** Graceful stop; SIGKILL after `graceMs`. Resolves true if it stopped by itself. */
  async sigterm(graceMs = 10_000): Promise<boolean> {
    if (this.app === null) return true;
    const app = this.app;
    this.app = null;
    let stopped = false;
    const done = app.shutdown().then(() => (stopped = true));
    await Promise.race([done, this.sim.clock.sleep(graceMs)]);
    if (!stopped) this.sigkill();
    this.proc = null;
    return stopped;
  }

  sigkill(): void {
    if (this.proc) this.proc.dead = true;
    this.app = null;
    this.proc = null;
  }
}

export interface SimOptions {
  logDir: string;
  start?: string;
  seed?: number;
  dataDir?: string;
}

export class Sim {
  readonly logDir: string;
  readonly dataDir: string;
  readonly rng: Rng;
  readonly clock: VirtualClock;
  readonly db: FakeDB;
  readonly gateway: FakeGateway;
  readonly catalog: FakeCatalogUpstream;
  readonly metrics = new FakeMetrics(false);
  readonly hosts = new Map<string, Host>();
  /** Lines pass through these before they are written (used to rewrite paths). */
  readonly rewrites: [string, string][] = [[pathToFileURL(ROOT).href + "/", "file:///srv/orderd/"]];
  private readonly files = new Map<string, string[]>();

  constructor(opts: SimOptions) {
    this.logDir = opts.logDir;
    mkdirSync(this.logDir, { recursive: true });
    this.dataDir = opts.dataDir ?? join(this.logDir, "data");
    this.rng = new Rng(opts.seed ?? 1);
    this.clock = new VirtualClock(parseTime(opts.start ?? "2026-10-12T10:00:00Z"));
    this.db = new FakeDB(this.clock, () => this.rng.uniform(2, 20));
    this.gateway = new FakeGateway(this.clock, this.rng, () => this.rng.uniform(200, 900));
    this.catalog = new FakeCatalogUpstream(this.clock, () => this.rng.uniform(800, 1600));
  }

  newId(): string {
    return this.rng.hex(32);
  }

  host(name: string, opts: { skew?: number; env?: Record<string, string>; version?: string } = {}): Host {
    const h = new Host(this, name, opts.skew ?? 0, opts.env ?? {}, opts.version ?? "2.8.1");
    this.hosts.set(name, h);
    return h;
  }

  write(path: string, line: string): void {
    for (const [from, to] of this.rewrites) line = line.replaceAll(from, to);
    let lines = this.files.get(path);
    if (!lines) this.files.set(path, (lines = []));
    lines.push(line);
  }

  /** Write a log line from something outside orderd (a supervisor, a load balancer). */
  logLine(path: string, host: string, comp: string, msg: string, fields: Record<string, unknown> = {}, opts: { skew?: number; level?: "info" | "warn" | "error" } = {}): void {
    const skew = opts.skew ?? 0;
    const clock = { now: () => this.clock.now() + skew, monotonic: () => this.clock.monotonic(), sleep: (ms: number) => this.clock.sleep(ms) };
    new Logger(host, comp, clock, (l) => this.write(path, l)).emit(opts.level ?? "info", msg, fields);
  }

  sleep(ms: number): Promise<void> {
    return this.clock.sleep(ms);
  }

  /** Sleep until a wall-clock time like '2026-10-12T10:05:00Z'. */
  until(when: string): Promise<void> {
    return this.clock.sleep(parseTime(when) - this.clock.now());
  }

  spawn(work: Promise<unknown>): void {
    work.catch((err) => {
      throw err;
    });
  }

  async run<T>(scenario: () => Promise<T>): Promise<T> {
    try {
      return await this.clock.drive(scenario());
    } finally {
      for (const [path, lines] of this.files) writeFileSync(path, lines.join("\n") + "\n");
    }
  }
}
