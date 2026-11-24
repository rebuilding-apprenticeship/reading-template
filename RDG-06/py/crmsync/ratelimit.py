"""A thread-safe token bucket used to stay under the CRM's request quota."""

from __future__ import annotations

import threading
import time
from typing import Callable


class TokenBucket:
    """Allows `rate` requests per second on average, with bursts of up to `capacity`.

    `acquire()` blocks until a token is available. The bucket starts full.
    """

    def __init__(
        self,
        rate: float,
        capacity: int,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        if rate <= 0 or capacity < 1:
            raise ValueError("rate must be positive and capacity at least 1")
        self._rate = rate
        self._capacity = float(capacity)
        self._tokens = float(capacity)
        self._clock = clock
        self._sleep = sleep
        self._updated = clock()
        self._lock = threading.Lock()

    def acquire(self) -> None:
        while True:
            with self._lock:
                now = self._clock()
                self._tokens = min(self._capacity, self._tokens + (now - self._updated) * self._rate)
                self._updated = now
                if self._tokens >= 1:
                    self._tokens -= 1
                    return
                wait = (1 - self._tokens) / self._rate
            # Sleep outside the lock so other threads can refill and check the bucket.
            self._sleep(wait)
