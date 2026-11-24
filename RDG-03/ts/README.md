# orderd (TypeScript) at the deployed commit

orderd takes orders over HTTP, stores them, and charges them in the background. This is the code that was running during all three incidents (version 2.8.1; 2.8.0 differs only in one config default, see `orderd/config.ts`). All times in the code are milliseconds.

| File | What it does |
|---|---|
| `orderd/app.ts` | wiring, startup order, shutdown |
| `orderd/api.ts` | HTTP handlers (`POST /orders`, `GET /orders/<id>`) |
| `orderd/catalog.ts` | product prices, cached from the catalog service and refreshed every few minutes |
| `orderd/spool.ts` | the durable job queue between the API and the workers |
| `orderd/worker.ts` | background workers: charge the order, mark it paid |
| `orderd/payments.ts` | the payment gateway client |
| `orderd/store.ts` | orders in the database |
| `orderd/config.ts`, `clock.ts`, `logs.ts` | settings, time, logging |
| `orderd/main.ts` | the production entry point (its adapters aren't part of this excerpt) |
| `incidents/A`, `B`, `C` | the log bundles. Start with each `README.md` |
| `devkit/` | runs orderd on your laptop on a simulated clock, with fake database, gateway and catalog |

## Reading a Node stack trace

Read it **top-down**. The first line is the error's name and message. Each `at` line below is a frame, innermost (where it was thrown) first: `at Function (file:///path:line:column)`. `<anonymous>` frames are built-ins such as `JSON.parse`. Frames marked `async` were resumed after an `await`. Node only records frames still on the stack plus the awaiting chain it can see, so async traces are often **truncated**: the caller that started the work may be missing. Paths start with `file:///srv/orderd/`, which is where this repository's `RDG-03/ts/` was deployed.

## The log format

One event per line, `logfmt`: `timestamp level=… host=… comp=… msg="…" key=value …`. The timestamp is that machine's own clock. Stack traces follow on the lines after an `error` line.

## Running orderd locally (to confirm a hypothesis)

The devkit runs the real orderd code in-process. Time is simulated, so ten minutes take under a second.

```ts
// RDG-03/ts/repro/incident_X.ts — run it with: python run.py run RDG-03 X
import { Sim } from "../devkit/sim.ts";

const sim = new Sim({ logDir: process.env.REPRO_OUT ?? "out", start: "2026-10-12T10:00:00Z", seed: 1 });
const host = sim.host("orders-1");          // also: { skew: 2500 (ms), env: {...}, version: "2.8.0" }

await sim.run(async () => {
  await host.start();                       // false if startup failed
  const [status, body] = await host.postOrder("cus_0001", [["sku-001", 2]]);
  await sim.sleep(30_000);                  // simulated milliseconds
  sim.spawn(host.postOrder("cus_0002", [["sku-002", 1]]));   // run something concurrently
  await host.sigterm(10_000);               // graceful stop; SIGKILL after the grace period
});                                         // logs: <logDir>/orders-1.log
```

What you can change: `sim.gateway.latency` and `sim.gateway.status` (functions returning ms and an HTTP status per call), `sim.db.latency`, `sim.catalog.latency` and `sim.catalog.products`, the host's `env` (any setting in `orderd/config.ts`), and `host.sigkill()`. `sim.gateway.charges` lists every charge the gateway made. `sim.rng` is the simulation's seeded random generator. `python run.py run` sets `REPRO_OUT` to a fresh directory and prints where it is.
