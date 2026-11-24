// A fresh tracker with the demo data, served on a free port, and a small client for it.
import { mkdtempSync } from "node:fs";
import type { AddressInfo } from "node:net";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { App } from "../tracker/app.ts";
import { defaults, type Settings } from "../tracker/config.ts";
import { seed } from "../tracker/db/seed.ts";
import { serve } from "../tracker/web/server.ts";

export class Client {
  readonly app: App;
  readonly port: number;
  constructor(app: App, port: number) {
    this.app = app;
    this.port = port;
  }

  async request(method: string, path: string, token: string | null = "tok-bob", body?: unknown, headers: Record<string, string> = {}) {
    const all: Record<string, string> = { ...headers };
    if (token) all.Authorization = `Bearer ${token}`;
    if (body !== undefined) all["Content-Type"] ??= "application/json";
    const resp = await fetch(`http://127.0.0.1:${this.port}${path}`, { method, headers: all, body: body === undefined ? undefined : JSON.stringify(body) });
    const text = await resp.text();
    return { status: resp.status, body: text ? JSON.parse(text) : null, headers: resp.headers };
  }

  /** Wait until the notifier has processed every outbox event. */
  async drain(): Promise<void> {
    for (let i = 0; i < 200; i++) {
      if (Number(this.app.db.one("SELECT COUNT(*) AS n FROM outbox WHERE processed_at IS NULL")!.n) === 0) return;
      await new Promise((r) => setTimeout(r, 20));
    }
    throw new Error("the notifier didn't drain the outbox within 4 s");
  }

  rows(sql: string): unknown[][] {
    return this.app.db.all(sql).map((r) => Object.values(r).map((v) => (typeof v === "bigint" ? Number(v) : v)));
  }
}

const running: Array<() => Promise<void>> = [];

export async function makeClient(settings: Partial<Settings> = {}): Promise<Client> {
  const dir = mkdtempSync(join(tmpdir(), "tracker-test-"));
  const app = new App(defaults({ dbPath: join(dir, "tracker.db"), pollSeconds: 0.1, ...settings }), () => "2026-11-16T09:30:00Z");
  app.migrate();
  seed(app.db);
  app.start();
  const server = serve(app);
  await new Promise<void>((r) => server.listen(0, "127.0.0.1", r));
  running.push(async () => {
    server.closeAllConnections();
    await new Promise((r) => server.close(r));
    await app.stop();
  });
  return new Client(app, (server.address() as AddressInfo).port);
}

export async function stopAll(): Promise<void> {
  while (running.length) await running.pop()!();
}

export const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));
