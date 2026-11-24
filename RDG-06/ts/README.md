# crmsync (TypeScript): agent-generated

An agent was given the ticket below and the CRM's API notes, and produced the code in `crmsync/` and the tests in `tests/sync.test.ts`. The tests pass. Nobody has reviewed it yet. That's you.

> **Ticket CRM-311.** Add a background job that syncs customer records from the CRM API every 5 minutes, with retries and rate limiting. Must not create duplicates.

| File | What it is |
|---|---|
| `crmsync/index.ts` | the package's exports, and `build()`, which wires up the production job |
| `crmsync/client.ts` | the CRM API client: one page per call, retries, rate limiting |
| `crmsync/rateLimit.ts` | a token bucket |
| `crmsync/store.ts` | SQLite tables for customers and the sync watermark (Node's built-in `node:sqlite`) |
| `crmsync/sync.ts` | one sync run: page through what changed since last time, upsert it, move the watermark |
| `crmsync/scheduler.ts` | runs the sync every 5 minutes |
| `tests/sync.test.ts`, `tests/helpers.ts`, `tests/subject.ts` | the agent's tests (18, all passing) |
| `sandbox/fakeCrm.ts` | **not generated:** a fake CRM for tests and experiments, written by the course team |
| `tests/issues.test.ts` | your tests (you create it) |

About 450 lines of generated code across six files. Run the tests with `python run.py run RDG-06` (Node 22.13 or newer, for `node:sqlite`).

## The CRM's customer API (from the CRM vendor's documentation)

```
GET /v2/customers?page=<n>&per_page=<m>[&updated_since=<timestamp>]
Authorization: Bearer <api key>
```

- `page` starts at 1. `per_page` is 1 to 100.
- `updated_since` returns only customers whose `updated_at` is at or after it. Customers are ordered by `updated_at`, then id.
- **All timestamps are UTC**, in and out, formatted `YYYY-MM-DDTHH:MM:SS`, with no offset and no fraction. Anything else is a 400.
- `200` body: `{"data": [{"id", "email", "name", "updated_at", …}], "page": n, "per_page": m, "total_pages": t}`. With no matches, `total_pages` is 1 and `data` is empty.
- `429 Too Many Requests` when you exceed 5 requests per second per API key. The `Retry-After` header says how many seconds to wait. Keys that keep ignoring it are suspended for an hour.
- `5xx`: temporary. Retry later.
- Records can change while you page through them. When one does, it moves to the end of the ordering, so pages can shift and overlap.

## The fake CRM

`sandbox/fakeCrm.ts` behaves as the documentation above says, in-process, on a clock you control. `world()` in `tests/helpers.ts` gives you a fresh one per test, with the clock stopped at 2026-11-16 09:00:00 UTC:

```ts
import { it } from "node:test";
import assert from "node:assert/strict";
import { world } from "./helpers.ts";          // import helpers first

it("issue 1: …", async () => {
  const w = world();
  w.crm.seed(3);                          // customers c0001..c0003, updated a second apart, ending now
  w.crm.put("c0002", { name: "New" });    // create or edit one; its updated_at becomes the clock's time
  w.crm.failNext(2, 503);                 // the next two requests fail (failNext(1, 429, 30) for a rate limit)
  w.crm.beforeRequest = (fake, params) => { /* change data between pages */ };
  const result = await w.makeSync(50).run();
  w.clock.advance(300_000);               // five minutes later (milliseconds)
  w.crm.requests;                         // the params of every request, in order
  w.sleeps;                               // every backoff sleep the client asked for, in ms
});
```

`makeSync()` builds the real `CustomerSync` and `CrmClient` around the fake, with a no-op sleep (recorded in `sleeps`), a silent logger, and the rate limiter set high enough not to matter. `w.store` is the real `CustomerStore`, in memory.

The tests import the code through `tests/subject.ts`, which lets the exercise checks point them at another build. Leave it as it is.
