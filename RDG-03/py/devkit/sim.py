"""The simulation: a virtual clock, fake upstreams, and hosts running the real orderd code."""

from __future__ import annotations

import asyncio
import copy
import datetime
import heapq
import random
from pathlib import Path
from typing import Awaitable, Callable

from orderd.app import App
from orderd.store import Order

ROOT = Path(__file__).resolve().parents[1]


def _parse_time(text: str) -> float:
    return datetime.datetime.fromisoformat(text.replace("Z", "+00:00")).timestamp()


class VirtualClock:
    """Simulated time. Nothing waits for real: sleeps resolve in time order, instantly."""

    def __init__(self, start_epoch: float) -> None:
        self._start = start_epoch
        self._t = 0.0
        self._timers: list[tuple[float, int, asyncio.Future]] = []
        self._seq = 0

    def now(self) -> float:
        return self._start + self._t

    def monotonic(self) -> float:
        return self._t

    async def sleep(self, seconds: float) -> None:
        fut = asyncio.get_running_loop().create_future()
        self._seq += 1
        heapq.heappush(self._timers, (self._t + max(0.0, seconds), self._seq, fut))
        await fut

    async def drive(self, main: Awaitable) -> object:
        task = asyncio.ensure_future(main)
        while True:
            for _ in range(25):  # let everything that is runnable run
                await asyncio.sleep(0)
            if task.done():
                return task.result()
            while self._timers and self._timers[0][2].cancelled():
                heapq.heappop(self._timers)
            if not self._timers:
                raise RuntimeError("simulation stuck: the scenario is waiting on something that never happens")
            when, _, fut = heapq.heappop(self._timers)
            self._t = when
            fut.set_result(None)


class HostClock:
    """A host's view of time: same passage of time, wall clock off by `skew` seconds."""

    def __init__(self, base: VirtualClock, skew: float) -> None:
        self._base = base
        self.skew = skew

    def now(self) -> float:
        return self._base.now() + self.skew

    def monotonic(self) -> float:
        return self._base.monotonic()

    async def sleep(self, seconds: float) -> None:
        await self._base.sleep(seconds)


class FakeDB:
    """The orders database. `latency()` returns seconds per query."""

    def __init__(self, clock: VirtualClock, latency: Callable[[], float]) -> None:
        self._clock = clock
        self.latency = latency
        self._rows: dict[str, Order] = {}
        self._counters: dict[str, int] = {}

    async def incr(self, name: str) -> int:
        await self._clock.sleep(self.latency())
        self._counters[name] = self._counters.get(name, 1000) + 1
        return self._counters[name]

    async def get(self, key: str) -> Order | None:
        await self._clock.sleep(self.latency())
        row = self._rows.get(key)
        return copy.deepcopy(row)

    async def put(self, key: str, value: Order) -> None:
        await self._clock.sleep(self.latency())
        self._rows[key] = copy.deepcopy(value)

    def order(self, key: str) -> Order | None:
        return self._rows.get(key)


class FakeGateway:
    """The payment gateway. Honours idempotency keys: a repeated key returns the first charge.

    `latency()` returns seconds per call; `status()` returns the HTTP status to answer with.
    A charge is made when the request arrives, even if the caller stops waiting.
    """

    def __init__(self, clock: VirtualClock, rng: random.Random, latency: Callable[[], float], status: Callable[[], int] = lambda: 200) -> None:
        self._clock = clock
        self._rng = rng
        self.latency = latency
        self.status = status
        self.by_key: dict[str, str] = {}
        self.charges: list[tuple[str, str, int]] = []  # (charge_id, reference, amount)

    async def charge(self, *, key: str, amount_cents: int, reference: str) -> dict:
        status = self.status()
        if status == 200 and key not in self.by_key:
            charge_id = "ch_" + "".join(self._rng.choice("0123456789abcdef") for _ in range(10))
            self.by_key[key] = charge_id
            self.charges.append((charge_id, reference, amount_cents))
        await self._clock.sleep(self.latency())
        if status != 200:
            return {"status": status}
        return {"status": 200, "charge_id": self.by_key[key]}


class FakeCatalogUpstream:
    """The catalog service. Edit `products` to change what the next fetch returns."""

    def __init__(self, clock: VirtualClock, latency: Callable[[], float], products: list[dict] | None = None, version: int = 1) -> None:
        self._clock = clock
        self.latency = latency
        self.version = version
        self.products = products if products is not None else default_products()

    async def fetch(self) -> dict:
        await self._clock.sleep(self.latency())
        return {"version": self.version, "products": [dict(p) for p in self.products]}


class FakeMetrics:
    def __init__(self, up: bool = False) -> None:
        self.up = up

    async def connect(self, addr: str) -> None:
        if not self.up:
            raise ConnectionRefusedError(111, "Connection refused")


def default_products(n: int = 240) -> list[dict]:
    rng = random.Random(7)
    kinds = ["mug", "tee", "cap", "tote", "sticker", "hoodie", "poster", "socks"]
    return [
        {"sku": f"sku-{i:03d}", "name": f"{rng.choice(kinds)} {i}", "price_cents": rng.randrange(300, 6000, 50)}
        for i in range(1, n + 1)
    ]


class Host:
    """One machine running orderd. Logs go to <log_dir>/<name>.log."""

    def __init__(self, sim: "Sim", name: str, skew: float, env: dict[str, str], version: str) -> None:
        self.sim = sim
        self.name = name
        self.clock = HostClock(sim.clock, skew)
        self.env = {"ORDERD_DATA_DIR": str(sim.data_dir / name), **env}
        self.version = version
        self.app: App | None = None
        self._req = 0
        self.log_path = sim.log_dir / f"{name}.log"

    def sink(self, line: str) -> None:
        self.sim.write(self.log_path, line)

    async def start(self) -> bool:
        """Start orderd. False if startup failed (the traceback is in the log)."""
        self.app = App(
            self.env, host=self.name, version=self.version, clock=self.clock, sink=self.sink,
            db=self.sim.db, gateway=self.sim.gateway, catalog_upstream=self.sim.catalog, metrics=self.sim.metrics,
            new_id=self.sim.new_id,
        )
        try:
            await self.app.start()
        except Exception:
            self.app.kill()
            self.app = None
            return False
        return True

    async def request(self, method: str, path: str, body: dict | None = None) -> tuple[int, dict]:
        if self.app is None:
            return 502, {"error": "connection refused"}
        self._req += 1
        return await self.app.api.handle(method, path, body, f"{self.name[-1]}-{self._req:05d}")

    async def post_order(self, customer: str, lines: list[tuple[str, int]]) -> tuple[int, dict]:
        return await self.request("POST", "/orders", {"customer": customer, "lines": [{"sku": s, "qty": q} for s, q in lines]})

    async def sigterm(self, grace: float = 10.0) -> bool:
        """Graceful stop; SIGKILL after `grace` seconds. True if it stopped by itself."""
        if self.app is None:
            return True
        app, self.app = self.app, None
        task = asyncio.ensure_future(app.shutdown())
        timer = asyncio.ensure_future(self.sim.clock.sleep(grace))
        done, _ = await asyncio.wait({task, timer}, return_when=asyncio.FIRST_COMPLETED)
        if task in done:
            timer.cancel()
            return True
        task.cancel()
        app.kill()
        return False

    def sigkill(self) -> None:
        if self.app is not None:
            self.app.kill()
            self.app = None


class Sim:
    def __init__(self, log_dir: str | Path, start: str = "2026-10-12T10:00:00Z", seed: int = 1, data_dir: str | Path | None = None) -> None:
        self.log_dir = Path(log_dir)
        self.log_dir.mkdir(parents=True, exist_ok=True)
        self.data_dir = Path(data_dir) if data_dir else self.log_dir / "data"
        self.rng = random.Random(seed)
        self.clock = VirtualClock(_parse_time(start))
        self.db = FakeDB(self.clock, lambda: self.rng.uniform(0.002, 0.02))
        self.gateway = FakeGateway(self.clock, self.rng, lambda: self.rng.uniform(0.2, 0.9))
        self.catalog = FakeCatalogUpstream(self.clock, lambda: self.rng.uniform(0.8, 1.6))
        self.metrics = FakeMetrics(up=False)
        self.hosts: dict[str, Host] = {}
        self._files: dict[Path, list[str]] = {}
        self._tasks: list[asyncio.Task] = []
        self.path_prefix = str(ROOT) + "/"
        self.deploy_prefix = "/srv/orderd/"

    def new_id(self) -> str:
        return "%032x" % self.rng.getrandbits(128)

    def host(self, name: str, *, skew: float = 0.0, env: dict[str, str] | None = None, version: str = "2.8.1") -> Host:
        h = Host(self, name, skew, env or {}, version)
        self.hosts[name] = h
        return h

    def write(self, path: Path, line: str) -> None:
        self._files.setdefault(path, []).append(line.replace(self.path_prefix, self.deploy_prefix))

    def logger_line(self, path: Path, host: str, comp: str, msg: str, skew: float = 0.0, level: str = "info", **fields) -> None:
        """Write a log line from something outside orderd (a supervisor, a load balancer)."""
        from orderd.logs import Logger

        Logger(host, comp, HostClock(self.clock, skew), lambda l: self.write(path, l))._emit(level, msg, fields)

    async def sleep(self, seconds: float) -> None:
        await self.clock.sleep(seconds)

    async def until(self, when: str) -> None:
        """Sleep until a wall-clock time like '2026-10-12T10:05:00Z'."""
        await self.clock.sleep(_parse_time(when) - self.clock.now())

    def spawn(self, aw: Awaitable) -> asyncio.Task:
        task = asyncio.ensure_future(aw)
        self._tasks.append(task)
        return task

    def run(self, scenario: Awaitable) -> object:
        async def main():
            try:
                return await self.clock.drive(scenario)
            finally:
                for task in asyncio.all_tasks():
                    if task is not asyncio.current_task():
                        task.cancel()

        try:
            return asyncio.run(main())
        finally:
            for path, lines in self._files.items():
                path.write_text("\n".join(lines) + "\n", encoding="utf-8")
