"""Time, in one place, so tests and the devkit can control it."""

from __future__ import annotations

import asyncio
import time
from typing import Awaitable, Protocol, TypeVar

T = TypeVar("T")


class Clock(Protocol):
    def now(self) -> float:
        """Wall-clock time, seconds since the epoch. Used for timestamps only."""

    def monotonic(self) -> float:
        """Seconds from an arbitrary start. Used for durations and deadlines."""

    async def sleep(self, seconds: float) -> None: ...


class RealClock:
    def now(self) -> float:
        return time.time()

    def monotonic(self) -> float:
        return time.monotonic()

    async def sleep(self, seconds: float) -> None:
        await asyncio.sleep(seconds)


async def wait_for(clock: Clock, aw: Awaitable[T], timeout: float) -> T:
    """Like asyncio.wait_for, but timed on ``clock``."""
    task = asyncio.ensure_future(aw)
    timer = asyncio.ensure_future(clock.sleep(timeout))
    done, _ = await asyncio.wait({task, timer}, return_when=asyncio.FIRST_COMPLETED)
    if task in done:
        timer.cancel()
        return task.result()
    task.cancel()
    raise TimeoutError(f"timed out after {timeout:g}s")
