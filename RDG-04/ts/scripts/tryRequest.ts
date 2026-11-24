// Send one request to a fresh tracker and show everything that ran: middleware, handler, SQL, the
// background job, and what changed in the database afterwards.
//
//     python run.py run RDG-04 comment     POST a comment on WEB-3 that mentions @dana
//     python run.py run RDG-04 close       PATCH WEB-2 to closed
//     python run.py run RDG-04 list        GET the open issues of WEB, two per page
//
// Run it after you've written your trace, to check it. --json prints only a summary (verify uses it).
import { mkdtempSync, rmSync } from "node:fs";
import type { AddressInfo } from "node:net";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { DatabaseSync } from "node:sqlite";
import { App } from "../tracker/app.ts";
import { defaults } from "../tracker/config.ts";
import { seed } from "../tracker/db/seed.ts";
import { Log } from "../tracker/logs.ts";
import { serve } from "../tracker/web/server.ts";

const NOW = "2026-11-16T09:30:00Z";
type Req = [string, string, string, unknown, Record<string, string>];
const COMMENT = { body: "Reproduced on staging with the new theme. @dana can you take a look?" };
const REQUESTS: Record<string, Req[]> = {
  comment: [
    ["POST", "/projects/WEB/issues/3/comments", "tok-bob", COMMENT, { "Idempotency-Key": "c-7f3a" }],
    ["POST", "/projects/WEB/issues/3/comments", "tok-bob", COMMENT, { "Idempotency-Key": "c-7f3a" }],
  ],
  close: [["PATCH", "/projects/WEB/issues/2", "tok-alice", { status: "closed" }, {}]],
  list: [
    ["GET", "/projects/WEB/issues?status=open&limit=2", "tok-carol", null, {}],
    ["GET", "/projects/WEB/issues?status=open&limit=2&cursor=2", "tok-carol", null, {}],
  ],
};

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

async function send(port: number, [method, path, token, body, headers]: Req) {
  const all: Record<string, string> = { Authorization: `Bearer ${token}`, ...headers };
  if (body !== null) all["Content-Type"] = "application/json";
  const resp = await fetch(`http://127.0.0.1:${port}${path}`, { method, headers: all, body: body === null ? undefined : JSON.stringify(body) });
  const text = await resp.text();
  await sleep(50); // let after-response hooks finish before the next request
  return { status: resp.status, body: text ? JSON.parse(text) : null, replay: resp.headers.get("Idempotent-Replay") === "true" };
}

/** Wait until the notifier has handled every event (on our own connection, so it isn't traced). */
async function waitForOutbox(path: string, timeoutMs = 5000) {
  const conn = new DatabaseSync(path);
  const deadline = Date.now() + timeoutMs;
  try {
    while (Date.now() < deadline) {
      const row = conn.prepare("SELECT COUNT(*) AS n FROM outbox WHERE processed_at IS NULL").get() as { n: number };
      if (Number(row.n) === 0) return;
      await sleep(50);
    }
  } finally {
    conn.close();
  }
}

function databaseState(path: string) {
  const conn = new DatabaseSync(path);
  const q = (sql: string) => (conn.prepare(sql).all() as Record<string, unknown>[]).map((r) => Object.values(r).map((v) => (typeof v === "bigint" ? Number(v) : v)));
  try {
    return {
      notifications: q("SELECT u.login, n.kind, n.text FROM notifications n JOIN users u ON u.id = n.user_id ORDER BY n.id"),
      watchers: q("SELECT i.number, u.login FROM watchers w JOIN issues i ON i.id = w.issue_id JOIN users u ON u.id = w.user_id " +
        "WHERE i.project_id = 1 ORDER BY i.number, u.id"),
      outbox: q("SELECT id, topic, processed_at IS NOT NULL FROM outbox ORDER BY id"),
      comments: q("SELECT id, issue_id, author_id, state FROM comments ORDER BY id"),
      idempotency_keys: q("SELECT user_id, key, status FROM idempotency_keys ORDER BY key"),
    };
  } finally {
    conn.close();
  }
}

/** JSON with keys sorted at every level, matching Python's json.dumps(sort_keys=True) spacing. */
function sortedJson(value: unknown): string {
  if (Array.isArray(value)) return `[${value.map(sortedJson).join(", ")}]`;
  if (value && typeof value === "object") {
    return `{${Object.keys(value).sort().map((k) => `${JSON.stringify(k)}: ${sortedJson((value as Record<string, unknown>)[k])}`).join(", ")}}`;
  }
  return JSON.stringify(value);
}

async function main(): Promise<number> {
  const args = process.argv.slice(2).filter((a) => !a.startsWith("--"));
  const quiet = process.argv.includes("--json");
  if (args.length !== 1 || !(args[0] in REQUESTS)) {
    console.log("usage: tryRequest.ts comment|close|list [--json]");
    return 2;
  }
  const tmp = mkdtempSync(join(tmpdir(), "tracker-"));
  const dbPath = join(tmp, "tracker.db");
  const log = new Log({ write: (line) => console.log(line) });
  const app = new App(defaults({ dbPath, pollSeconds: 0.2 }), () => NOW, log);
  app.migrate();
  seed(app.db);
  app.start();
  const server = serve(app);
  await new Promise<void>((r) => server.listen(0, "127.0.0.1", r));
  const port = (server.address() as AddressInfo).port;
  log.tracing = log.sqlEnabled = !quiet;
  const results = [];
  try {
    for (const [i, req] of REQUESTS[args[0]].entries()) {
      if (!quiet) console.log(`\n=== request ${i + 1}: ${req[0]} ${req[1]} as ${req[2].replace(/^tok-/, "")}`);
      const r = await send(port, req);
      results.push(r);
      if (!quiet) {
        console.log(`=== response ${i + 1}: ${r.status}` + (r.replay ? " (Idempotent-Replay)" : ""));
        console.log(JSON.stringify(r.body, null, 2));
      }
      await waitForOutbox(dbPath);
    }
  } finally {
    log.tracing = log.sqlEnabled = false;
    await new Promise((r) => server.close(r));
    await app.stop();
  }
  const summary = { responses: results, ...databaseState(dbPath) };
  app.db.close();
  rmSync(tmp, { recursive: true, force: true });
  if (quiet) {
    console.log(sortedJson(summary));
  } else {
    console.log("\n=== afterwards, in the database");
    for (const name of ["notifications", "watchers", "outbox"] as const) {
      console.log(`${name}:`);
      for (const row of summary[name]) console.log(`  ${JSON.stringify(row)}`);
    }
  }
  return 0;
}

process.exitCode = await main();
