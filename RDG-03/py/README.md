# orderd (Python) at the deployed commit

orderd takes orders over HTTP, stores them, and charges them in the background. This is the code that was running during all three incidents (version 2.8.1; 2.8.0 differs only in one config default, see `orderd/config.py`).

| File | What it does |
|---|---|
| `orderd/app.py` | wiring, startup order, shutdown |
| `orderd/api.py` | HTTP handlers (`POST /orders`, `GET /orders/<id>`) |
| `orderd/catalog.py` | product prices, cached from the catalog service and refreshed every few minutes |
| `orderd/spool.py` | the durable job queue between the API and the workers |
| `orderd/worker.py` | background workers: charge the order, mark it paid |
| `orderd/payments.py` | the payment gateway client |
| `orderd/store.py` | orders in the database |
| `orderd/config.py`, `clock.py`, `logs.py` | settings, time, logging |
| `orderd/main.py` | the production entry point (its adapters aren't part of this excerpt) |
| `incidents/A`, `B`, `C` | the log bundles. Start with each `README.md` |
| `devkit/` | runs orderd on your laptop on a simulated clock, with fake database, gateway and catalog |

## Reading a Python traceback

Read it **bottom-up**. The last line is the exception and its message. The frames above it go from the outermost call (top) to the line that raised (bottom). Each frame shows `File "...", line N, in function` and the source line; the `^^^^` markers point at the expression that failed. A traceback starts at the frame where the exception was *caught and logged*, so it can be shorter than the whole call stack. Paths start with `/srv/orderd/`, which is where this repository's `RDG-03/py/` was deployed; `/usr/local/lib/python3/` is the standard library.

## The log format

One event per line, `logfmt`: `timestamp level=… host=… comp=… msg="…" key=value …`. The timestamp is that machine's own clock. Tracebacks follow on the lines after an `error` line.

## Running orderd locally (to confirm a hypothesis)

The devkit runs the real orderd code in-process. Time is simulated, so ten minutes take a second or two.

```python
# RDG-03/py/repro/incident_X.py — run it with: python run.py run RDG-03 X
import os
from devkit import Sim

sim = Sim(log_dir=os.environ.get("REPRO_OUT", "out"), start="2026-10-12T10:00:00Z", seed=1)
host = sim.host("orders-1")                 # also: skew=2.5 (seconds), env={...}, version="2.8.0"

async def scenario():
    await host.start()                      # False if startup failed
    status, body = await host.post_order("cus_0001", [("sku-001", 2)])
    await sim.sleep(30)                     # simulated seconds
    sim.spawn(host.post_order("cus_0002", [("sku-002", 1)]))   # run something concurrently
    await host.sigterm(grace=10)            # graceful stop; SIGKILL after grace

sim.run(scenario())                         # logs: <log_dir>/orders-1.log
```

What you can change: `sim.gateway.latency` and `sim.gateway.status` (functions returning seconds and an HTTP status per call), `sim.db.latency`, `sim.catalog.latency` and `sim.catalog.products`, the host's `env` (any setting in `orderd/config.py`), and `host.sigkill()`. `sim.gateway.charges` lists every charge the gateway made. `sim.rng` is the simulation's seeded random generator. `python run.py run` sets `REPRO_OUT` to a fresh directory and prints where it is.
