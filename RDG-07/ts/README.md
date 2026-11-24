# The connection pool (TypeScript)

The ledger service's database layer keeps a pool of connections that request handlers borrow and return. This is the pool, with an in-memory fake of the driver so it runs on your laptop.

| File | What it does |
|---|---|
| `pool/pool.ts` | the pool: `acquire`, `release`, health checks, the reaper, `close`, `stats`. **This is what you read.** |
| `pool/fakedb.ts` | the fake driver: connections with `execute`, `ping`, `reset`, `close`, and configurable latency and failures |
| `tests/pool.test.ts`, `tests/helpers.ts` | the pool's tests. They pass. Run them with `python run.py run RDG-07` |
| `stress.ts` | a stress run: many concurrent tasks, a small pool, short timeouts. **Run it only after your write-up**: `python run.py run RDG-07 stress` |

## Async concurrency you'll meet

- There are no threads, and no locks. Code between two `await`s runs without anything else interleaving. That is the only atomicity there is.
- Every `await` is a point where any other task may run: another request's `acquire` or `release`, the reaper, or a timer callback. Read each `await` as "anything can happen here", and ask what the code assumed before it that may not hold after it.
- `setTimeout` callbacks run between other callbacks, never in the middle of one. A promise's `resolve` or `reject` only takes effect the first time; later calls are silently ignored.
- The tests and stress run use `FakeDatabase` latencies (`db.resetLatency = () => 2`) to make I/O take time, the way a real network would. Those latencies are real timers.

## A demonstration (optional)

If you want to show the race you found, write `demo/race_demo.ts`: a script that sets up the interleaving on purpose (with latencies and timeouts you choose, not by running blindly) and exits **1** if the bug showed, **0** if it didn't (set `process.exitCode`). Import the pool from `../pool/pool.ts`; run it with `python run.py run RDG-07 demo`. The checks run it against this code (it should fail at least once) and against a fixed build (it should never fail).
