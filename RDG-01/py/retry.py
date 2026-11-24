"""Retry a flaky operation with capped exponential backoff and full jitter.

Used by the HTTP and queue clients. Callers pass ``sleep``, ``clock`` and
``rand`` only in tests.
"""

from __future__ import annotations

import random
import time
from typing import Callable, TypeVar

T = TypeVar("T")

# Errors that usually mean "try again": the network blipped, the peer was busy.
TRANSIENT: tuple[type[BaseException], ...] = (TimeoutError, ConnectionError)


def retry(
    op: Callable[[], T],
    *,
    attempts: int = 4,
    base_delay: float = 0.2,
    max_delay: float = 5.0,
    deadline: float | None = None,
    retry_on: tuple[type[BaseException], ...] = TRANSIENT,
    on_retry: Callable[[int, BaseException, float], None] | None = None,
    sleep: Callable[[float], None] = time.sleep,
    clock: Callable[[], float] = time.monotonic,
    rand: Callable[[], float] = random.random,
) -> T:
    """Call ``op`` until it succeeds, retrying up to ``attempts`` times on transient errors.

    Waits between tries grow exponentially from ``base_delay`` seconds, are capped
    at ``max_delay``, and are randomised so that many clients don't retry in step.
    If ``deadline`` (seconds) is given, gives up once it has passed. An exception
    with ``retryable = False`` is never retried.
    """
    if attempts < 1:
        raise ValueError("attempts must be at least 1")
    started = clock()
    for attempt in range(attempts):
        try:
            return op()
        except retry_on as exc:
            if getattr(exc, "retryable", True) is False:
                raise
            if attempt == attempts - 1:
                raise
            delay = min(max_delay, base_delay * 2**attempt) * rand()
            if deadline is not None and clock() - started + delay > deadline:
                raise
            if on_retry is not None:
                on_retry(attempt + 1, exc, delay)
            sleep(delay)
    raise AssertionError("unreachable")
