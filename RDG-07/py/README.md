# The connection pool (Python)

The ledger service's database layer keeps a pool of connections that request threads borrow and return. This is the pool, with an in-memory fake of the driver so it runs on your laptop.

| File | What it does |
|---|---|
| `pool/pool.py` | the pool: `acquire`, `release`, health checks, the reaper, `close`, `stats`. **This is what you read.** |
| `pool/fakedb.py` | the fake driver: connections with `execute`, `ping`, `reset`, `close`, and configurable latency and failures |
| `tests/test_pool.py`, `tests/conftest.py` | the pool's tests. They pass. Run them with `python run.py run RDG-07` |
| `stress.py` | a stress run: many threads, a small pool, short timeouts. **Run it only after your write-up**: `python run.py run RDG-07 stress` |

## Python concurrency you'll meet

- `threading.Lock` used as `with self._lock:` is held for exactly the indented block. Anything after the block runs without it.
- `threading.Event`: `set()` wakes everyone blocked in `wait()`; `wait(timeout)` returns `True` if the event was set and `False` if the timeout ran out first. A `False` says nothing about what other threads are doing at that moment.
- The GIL makes single bytecode operations on built-in objects atomic (reading an attribute, `deque.append`), not sequences of them (`if x in q: q.remove(x)`, `n += 1`). Don't rely on it for anything you would need a lock for in another language; do use it to decide when an unlocked read is harmless.
- The pool's tests and stress run use `FakeDatabase` latencies (`db.reset_latency = lambda: 0.002`) to make I/O take time, the way a real network would.

## A demonstration (optional)

If you want to show the race you found, write `demo/race_demo.py`: a script that sets up the interleaving on purpose (with latencies and timeouts you choose, not by running blindly) and exits **1** if the bug showed, **0** if it didn't. Import the pool with `from pool import ...`; run it with `python run.py run RDG-07 demo`. The checks run it against this code (it should fail at least once) and against a fixed build (it should never fail).
