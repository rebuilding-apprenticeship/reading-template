"""Per-key token-bucket rate limiting.

Each key (a client id, an API token, an IP) gets a bucket that holds up to
``burst`` tokens and refills continuously at ``rate`` tokens per second. A request
costs tokens; if the bucket doesn't hold enough, the request is refused and told
how long to wait.

Buckets are created lazily on first use and refilled lazily on access, so an idle
key costs nothing but its memory. At most ``max_keys`` buckets are kept; beyond
that the least recently used bucket is dropped (a dropped key starts full again).
"""

from __future__ import annotations

import math
import time
from collections import OrderedDict
from dataclasses import dataclass
from typing import Callable

__all__ = ["Decision", "RateLimiter"]

# Tolerance for float error when the caller waits exactly ``retry_after``.
_EPSILON = 1e-9


@dataclass(frozen=True)
class Decision:
    allowed: bool
    remaining: int
    """Whole tokens left in the bucket after this decision."""
    retry_after: float
    """Seconds until ``cost`` tokens will be available. 0.0 when allowed."""


@dataclass
class _Bucket:
    tokens: float
    updated: float


class RateLimiter:
    def __init__(
        self,
        rate: float,
        burst: int,
        *,
        clock: Callable[[], float] = time.monotonic,
        max_keys: int = 10_000,
    ) -> None:
        if not rate > 0:
            raise ValueError(f"rate must be positive, got {rate!r}")
        if burst < 1:
            raise ValueError(f"burst must be at least 1, got {burst!r}")
        if max_keys < 1:
            raise ValueError(f"max_keys must be at least 1, got {max_keys!r}")
        self.rate = float(rate)
        self.burst = burst
        self._clock = clock
        self._max_keys = max_keys
        self._buckets: OrderedDict[str, _Bucket] = OrderedDict()

    def __len__(self) -> int:
        """Number of keys currently tracked."""
        return len(self._buckets)

    def acquire(self, key: str, cost: int = 1) -> Decision:
        """Take ``cost`` tokens from ``key``'s bucket if it holds that many."""
        if cost < 1:
            raise ValueError(f"cost must be at least 1, got {cost!r}")
        bucket = self._bucket(key)
        if cost > self.burst:
            # Can never succeed, however long the caller waits.
            return Decision(False, math.floor(bucket.tokens), math.inf)
        if bucket.tokens + _EPSILON >= cost:
            bucket.tokens = max(0.0, bucket.tokens - cost)
            return Decision(True, math.floor(bucket.tokens), 0.0)
        wait = (cost - bucket.tokens) / self.rate
        return Decision(False, math.floor(bucket.tokens), wait)

    def allow(self, key: str, cost: int = 1) -> bool:
        return self.acquire(key, cost).allowed

    def peek(self, key: str) -> int:
        """Whole tokens ``key`` could spend right now. Doesn't consume or track anything."""
        bucket = self._buckets.get(key)
        if bucket is None:
            return self.burst
        self._refill(bucket)
        return math.floor(bucket.tokens)

    def reset(self, key: str) -> None:
        """Forget ``key``: its next request sees a full bucket."""
        self._buckets.pop(key, None)

    def _bucket(self, key: str) -> _Bucket:
        bucket = self._buckets.get(key)
        if bucket is None:
            bucket = _Bucket(tokens=float(self.burst), updated=self._clock())
            self._buckets[key] = bucket
            if len(self._buckets) > self._max_keys:
                self._buckets.popitem(last=False)
        else:
            self._buckets.move_to_end(key)
            self._refill(bucket)
        return bucket

    def _refill(self, bucket: _Bucket) -> None:
        now = self._clock()
        elapsed = max(0.0, now - bucket.updated)
        bucket.tokens = min(float(self.burst), bucket.tokens + elapsed * self.rate)
        bucket.updated = now
