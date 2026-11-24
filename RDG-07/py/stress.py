"""Stress run for the pool: many threads, a small pool, short timeouts, slow session resets.

Run it AFTER your write-up:  python run.py run RDG-07 stress
It prints what it saw and exits 1 if the pool broke one of its own invariants, 0 otherwise.
Races are probabilistic: a clean run proves nothing, and a failing run proves something.

Settings (environment variables): STRESS_SECONDS (default 3), STRESS_THREADS (default 12),
STRESS_SEED (default: random).
"""

from __future__ import annotations

import os
import random
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from pool import FakeDatabase, Pool, PoolConfig, PoolTimeout  # noqa: E402

SECONDS = float(os.environ.get("STRESS_SECONDS", "3"))
THREADS = int(os.environ.get("STRESS_THREADS", "10"))
SEED = int(os.environ.get("STRESS_SEED") or random.randrange(1 << 30))
MAX_SIZE = 4


def main() -> int:
    rng = random.Random(SEED)
    rng_lock = threading.Lock()

    def jitter(low: float, high: float) -> float:
        with rng_lock:
            return rng.uniform(low, high)

    db = FakeDatabase()
    db.reset_latency = lambda: jitter(0.0, 0.001)
    pool = Pool(db.connect, PoolConfig(max_size=MAX_SIZE, min_idle=0, reaper_interval=3600), start_reaper=False)
    stop = time.monotonic() + SECONDS
    counts = {"ok": 0, "timeouts": 0, "errors": 0}
    counts_lock = threading.Lock()

    def worker() -> None:
        while time.monotonic() < stop:
            try:
                conn = pool.acquire(timeout=jitter(0.002, 0.020))
            except PoolTimeout:
                with counts_lock:
                    counts["timeouts"] += 1
                continue
            except Exception:
                with counts_lock:
                    counts["errors"] += 1
                continue
            try:
                conn.execute("BEGIN")
                time.sleep(jitter(0.0, 0.004))
            finally:
                pool.release(conn)
            with counts_lock:
                counts["ok"] += 1

    print(f"stress: {THREADS} threads, max_size={MAX_SIZE}, {SECONDS:g}s, seed={SEED}")
    threads = [threading.Thread(target=worker) for _ in range(THREADS)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    time.sleep(0.05)  # let any release still resetting a connection finish

    s = pool.stats()
    print(f"stress: {counts['ok']} acquire/release cycles, {counts['timeouts']} timeouts, {counts['errors']} other errors")
    print(f"stress: at rest: size={s.size} idle={s.idle} in_use={s.in_use} waiting={s.waiting}")
    problems = []
    if s.in_use or s.waiting:
        problems.append(f"nothing is running, yet in_use={s.in_use} and waiting={s.waiting}")
    if s.size != s.idle + s.in_use:
        missing = s.size - s.idle - s.in_use
        problems.append(
            f"size={s.size} but idle + in_use = {s.idle + s.in_use}: {missing} connection(s) are owned by the pool "
            "and reachable by nobody. That capacity is lost for good."
        )
    if db.open_connections != s.size:
        problems.append(f"the database has {db.open_connections} open connections but the pool counts {s.size}")
    if s.size > MAX_SIZE:
        problems.append(f"size={s.size} is above max_size={MAX_SIZE}")
    pool.close()
    if problems:
        for p in problems:
            print("stress: INVARIANT BROKEN: " + p)
        print(f"stress: reproduce with STRESS_SEED={SEED} (timing still varies run to run)")
        return 1
    print("stress: no invariant broken in this run. That is not a proof: try again, or longer.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
