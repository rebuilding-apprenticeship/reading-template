"""A thread-safe connection pool.

Used by the ledger service's database layer: every request thread borrows a connection with
``acquire()`` (or ``with pool.connection() as conn:``) and gives it back with ``release()``.

Design notes
------------
* One lock (``_lock``) protects all of the pool's bookkeeping. It is never held during I/O:
  connecting, pinging, resetting and closing all happen outside it.
* ``_size`` counts every connection the pool owns, including ones still being opened. A thread
  that decides to open a connection reserves the slot first (``_size += 1`` under the lock), so
  concurrent callers can never overshoot ``max_size``.
* When the pool is exhausted, callers queue as ``_Waiter`` objects (FIFO). A returned connection
  is handed directly to the oldest waiter instead of going back to the idle list, so a newly
  arriving caller can't jump the queue.
* A background reaper thread closes connections that have been idle too long (keeping at least
  ``min_idle``) or have outlived ``max_lifetime``, and opens new ones to get back to ``min_idle``.
"""

from __future__ import annotations

import threading
import time
from collections import deque
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Callable, Iterator

from .fakedb import DbError, FakeConnection


class PoolTimeout(Exception):
    """No connection became available within the acquire timeout."""


class PoolClosed(Exception):
    """The pool has been closed."""


@dataclass(frozen=True)
class PoolConfig:
    max_size: int = 10
    min_idle: int = 2
    acquire_timeout: float = 5.0  # seconds
    idle_timeout: float = 300.0  # the reaper closes connections idle longer than this (above min_idle)
    max_lifetime: float = 1800.0  # no connection is used once it is older than this
    health_check_after: float = 30.0  # ping a connection on acquire if it has been idle this long
    reaper_interval: float = 10.0

    def __post_init__(self) -> None:
        if self.max_size < 1:
            raise ValueError("max_size must be at least 1")
        if not 0 <= self.min_idle <= self.max_size:
            raise ValueError("min_idle must be between 0 and max_size")


@dataclass(frozen=True)
class PoolStats:
    size: int  # connections the pool owns, including ones being opened
    idle: int
    in_use: int
    waiting: int
    opened: int
    closed: int
    acquired: int
    timeouts: int
    discarded: int


class PooledConnection:
    """A connection owned by the pool. Callers use ``execute``; the pool uses the rest."""

    __slots__ = ("raw", "created_at", "idle_since")

    def __init__(self, raw: FakeConnection, now: float) -> None:
        self.raw = raw
        self.created_at = now
        self.idle_since = now

    def execute(self, sql: str) -> None:
        self.raw.execute(sql)

    def __repr__(self) -> str:
        return f"<PooledConnection {self.raw.id}>"


class _Waiter:
    """A caller queued in acquire(). Whoever serves it sets ``conn`` (or ``error``), then ``ready``.

    ``conn`` stays None if the waiter is woken without a connection because capacity was freed:
    it should loop round and try again.
    """

    __slots__ = ("ready", "conn", "error")

    def __init__(self) -> None:
        self.ready = threading.Event()
        self.conn: PooledConnection | None = None
        self.error: Exception | None = None


class _Counters:
    __slots__ = ("opened", "closed", "acquired", "timeouts", "discarded")

    def __init__(self) -> None:
        self.opened = self.closed = self.acquired = self.timeouts = self.discarded = 0


class Pool:
    def __init__(
        self,
        connect: Callable[[], FakeConnection],
        config: PoolConfig | None = None,
        clock: Callable[[], float] = time.monotonic,
        start_reaper: bool = True,
    ) -> None:
        self._connect = connect
        self._config = config or PoolConfig()
        self._clock = clock
        self._lock = threading.Lock()
        self._idle: deque[PooledConnection] = deque()  # oldest on the left, most recently returned on the right
        self._in_use: set[PooledConnection] = set()
        self._waiters: deque[_Waiter] = deque()
        self._size = 0
        self._closed = False
        self._counters = _Counters()
        self._stop = threading.Event()
        self._reaper: threading.Thread | None = None
        if start_reaper:
            self._reaper = threading.Thread(target=self._reaper_loop, name="pool-reaper", daemon=True)
            self._reaper.start()

    # --- borrowing -----------------------------------------------------------------------------

    def acquire(self, timeout: float | None = None) -> PooledConnection:
        """Borrow a connection, waiting up to ``timeout`` seconds (default: the configured one)."""
        timeout = self._config.acquire_timeout if timeout is None else timeout
        deadline = self._clock() + timeout
        while True:
            conn: PooledConnection | None = None
            waiter: _Waiter | None = None
            must_open = False
            with self._lock:
                if self._closed:
                    raise PoolClosed("pool is closed")
                if self._idle:
                    conn = self._idle.pop()  # most recently used: warmest, least likely to be stale
                elif self._size < self._config.max_size:
                    self._size += 1  # reserve the slot before opening, outside the lock
                    must_open = True
                else:
                    waiter = _Waiter()
                    self._waiters.append(waiter)

            if must_open:
                conn = self._open()
            elif waiter is not None:
                remaining = deadline - self._clock()
                if not waiter.ready.wait(max(0.0, remaining)):
                    with self._lock:
                        # We timed out. Everyone who serves a waiter takes it off the queue under
                        # this lock, so if we are still queued nobody has picked us, and once we
                        # leave nobody can. If we are not queued, the waiter was served and
                        # `ready` was set before our wait() returned, so there is nothing to undo.
                        if waiter in self._waiters:
                            self._waiters.remove(waiter)
                        self._counters.timeouts += 1
                    raise PoolTimeout(f"no connection available within {timeout:.3f}s")
                if waiter.error is not None:
                    raise waiter.error
                if waiter.conn is None:
                    continue  # capacity was freed for us; go round and take it
                conn = waiter.conn

            assert conn is not None
            if not self._usable(conn):
                self._discard(conn)
                if self._clock() >= deadline:
                    raise PoolTimeout(f"no healthy connection available within {timeout:.3f}s")
                continue
            with self._lock:
                self._in_use.add(conn)
                self._counters.acquired += 1
            return conn

    def release(self, conn: PooledConnection) -> None:
        """Give a connection back. Its session is reset before anyone else can use it."""
        with self._lock:
            if conn not in self._in_use:
                raise ValueError(f"{conn!r} is not checked out from this pool")
            self._in_use.remove(conn)
            closing = self._closed
            # Take the next waiter now, while we hold the lock, so that a caller arriving during
            # the reset below can't take this connection from someone who has waited longer.
            waiter = self._waiters.popleft() if (self._waiters and not closing) else None

        if closing:
            self._close_conn(conn, count_slot=True)
            return

        try:
            conn.raw.reset()  # rolls back anything the caller left open; I/O, so outside the lock
        except DbError:
            self._discard(conn, waiter)
            return

        # Written outside the lock: safe, because until we hand the connection over or put it back
        # (both under the lock, or through the waiter's event) nobody else has a reference to it.
        conn.idle_since = self._clock()
        if waiter is not None:
            waiter.conn = conn
            waiter.ready.set()
            return
        with self._lock:
            if self._closed:
                closing = True
            else:
                self._idle.append(conn)
        if closing:
            self._close_conn(conn, count_slot=True)

    @contextmanager
    def connection(self, timeout: float | None = None) -> Iterator[PooledConnection]:
        conn = self.acquire(timeout)
        try:
            yield conn
        finally:
            self.release(conn)

    # --- opening, checking and discarding ------------------------------------------------------

    def _open(self) -> PooledConnection:
        """Open a connection for a slot the caller has already reserved in ``_size``."""
        try:
            raw = self._connect()
        except Exception:
            with self._lock:
                self._size -= 1
                self._wake_one_locked()  # the slot is free again: let a waiter try to open it
            raise
        with self._lock:
            self._counters.opened += 1
        return PooledConnection(raw, self._clock())

    def _usable(self, conn: PooledConnection) -> bool:
        now = self._clock()
        if now - conn.created_at >= self._config.max_lifetime:
            return False
        if now - conn.idle_since >= self._config.health_check_after:
            try:
                return conn.raw.ping()
            except DbError:
                return False
        return True

    def _discard(self, conn: PooledConnection, waiter: _Waiter | None = None) -> None:
        """Drop a connection the pool owns and free its slot. Wakes ``waiter`` (or the next one)."""
        with self._lock:
            self._size -= 1
            self._counters.discarded += 1
            self._in_use.discard(conn)
            if waiter is not None:
                waiter.ready.set()  # no connection: it will loop round and use the freed slot
            else:
                self._wake_one_locked()
        self._close_conn(conn)

    def _wake_one_locked(self) -> None:
        if self._waiters and not self._closed:
            self._waiters.popleft().ready.set()

    def _close_conn(self, conn: PooledConnection, count_slot: bool = False) -> None:
        if count_slot:
            with self._lock:
                self._size -= 1
        try:
            conn.raw.close()
        except DbError:
            pass
        with self._lock:
            self._counters.closed += 1

    # --- the reaper ----------------------------------------------------------------------------

    def _reaper_loop(self) -> None:
        # `_stop` is a threading.Event, so reading it needs no lock.
        while not self._stop.wait(self._config.reaper_interval):
            try:
                self.reap()
            except Exception:
                pass  # a failed pass is retried on the next interval

    def reap(self) -> None:
        """One reaper pass: close stale idle connections, then top up to ``min_idle``.

        The reaper thread calls this every ``reaper_interval`` seconds. Tests call it directly.
        """
        now = self._clock()
        expired: list[PooledConnection] = []
        with self._lock:
            if self._closed:
                return
            surplus = len(self._idle) - self._config.min_idle
            keep: deque[PooledConnection] = deque()
            for conn in self._idle:  # oldest first
                if now - conn.created_at >= self._config.max_lifetime:
                    expired.append(conn)
                elif surplus > 0 and now - conn.idle_since >= self._config.idle_timeout:
                    expired.append(conn)
                    surplus -= 1
                else:
                    keep.append(conn)
            self._idle = keep
            self._size -= len(expired)
            missing = max(0, min(self._config.min_idle - len(self._idle), self._config.max_size - self._size))
            self._size += missing  # reserve the slots we're about to open

        for conn in expired:
            self._close_conn(conn)
        for _ in range(missing):
            try:
                conn = self._open()
            except Exception:
                continue  # _open gave the slot back; try again next pass
            with self._lock:
                if self._closed:
                    closing = True
                else:
                    closing = False
                    if self._waiters:
                        waiter = self._waiters.popleft()
                        waiter.conn = conn
                        waiter.ready.set()
                    else:
                        self._idle.append(conn)
            if closing:
                self._close_conn(conn, count_slot=True)

    # --- shutting down and reporting -----------------------------------------------------------

    def close(self) -> None:
        """Close idle connections now, and in-use ones as they are released. Fails all waiters."""
        with self._lock:
            if self._closed:
                return
            self._closed = True
            idle = list(self._idle)
            self._idle.clear()
            self._size -= len(idle)
            waiters = list(self._waiters)
            self._waiters.clear()
            for waiter in waiters:
                waiter.error = PoolClosed("pool closed while waiting")
                waiter.ready.set()
        self._stop.set()
        if self._reaper is not None and self._reaper is not threading.current_thread():
            self._reaper.join(timeout=5)
        for conn in idle:
            self._close_conn(conn)

    def stats(self) -> PoolStats:
        """A consistent snapshot, taken under the lock."""
        with self._lock:
            c = self._counters
            return PoolStats(
                size=self._size,
                idle=len(self._idle),
                in_use=len(self._in_use),
                waiting=len(self._waiters),
                opened=c.opened,
                closed=c.closed,
                acquired=c.acquired,
                timeouts=c.timeouts,
                discarded=c.discarded,
            )

    @property
    def closed(self) -> bool:
        # Read without the lock: a bool attribute read is atomic, and a caller that races with
        # close() gets either answer, which it would anyway a moment later.
        return self._closed
