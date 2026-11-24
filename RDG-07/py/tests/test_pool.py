"""Tests for the connection pool. Run with: python run.py run RDG-07"""

from __future__ import annotations

import threading
import time

import pytest

from conftest import FakeClock
from pool import PoolClosed, PoolTimeout


def test_reuses_a_released_connection(make_pool, db):
    pool = make_pool(max_size=2)
    first = pool.acquire()
    pool.release(first)
    second = pool.acquire()
    assert second is first
    assert db.opened == 1


def test_opens_lazily_up_to_max_size(make_pool, db):
    pool = make_pool(max_size=3)
    conns = [pool.acquire() for _ in range(3)]
    assert len({c.raw.id for c in conns}) == 3
    assert pool.stats().size == 3 and pool.stats().in_use == 3
    for c in conns:
        pool.release(c)
    assert pool.stats().idle == 3 and pool.stats().in_use == 0


def test_never_opens_more_than_max_size_under_contention(make_pool, db):
    db.connect_latency = lambda: 0.005
    pool = make_pool(max_size=4)
    peak = []
    errors = []

    def worker():
        try:
            for _ in range(20):
                with pool.connection(timeout=2) as conn:
                    conn.execute("SELECT 1")
                    peak.append(pool.stats().size)
        except Exception as exc:  # pragma: no cover - reported below
            errors.append(exc)

    threads = [threading.Thread(target=worker) for _ in range(10)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert not errors
    assert max(peak) <= 4
    assert db.opened <= 4
    stats = pool.stats()
    assert stats.in_use == 0 and stats.waiting == 0
    assert stats.idle == stats.size


def test_times_out_when_exhausted(make_pool):
    pool = make_pool(max_size=1)
    held = pool.acquire()
    started = time.monotonic()
    with pytest.raises(PoolTimeout):
        pool.acquire(timeout=0.05)
    assert time.monotonic() - started >= 0.05
    stats = pool.stats()
    assert stats.timeouts == 1 and stats.waiting == 0
    pool.release(held)


def test_waiter_gets_the_released_connection(make_pool):
    pool = make_pool(max_size=1)
    held = pool.acquire()
    got = []
    t = threading.Thread(target=lambda: got.append(pool.acquire(timeout=2)))
    t.start()
    time.sleep(0.05)
    assert pool.stats().waiting == 1
    pool.release(held)
    t.join()
    assert got == [held]
    assert pool.stats().in_use == 1


def test_waiters_are_served_in_order(make_pool):
    pool = make_pool(max_size=1)
    held = pool.acquire()
    order = []

    def wait_for_it(name):
        conn = pool.acquire(timeout=2)
        order.append(name)
        time.sleep(0.01)
        pool.release(conn)

    threads = []
    for name in "abc":
        t = threading.Thread(target=wait_for_it, args=(name,))
        t.start()
        threads.append(t)
        time.sleep(0.03)  # make sure they queue in this order
    pool.release(held)
    for t in threads:
        t.join()
    assert order == ["a", "b", "c"]


def test_release_rolls_back_an_open_transaction(make_pool):
    pool = make_pool(max_size=1)
    conn = pool.acquire()
    conn.execute("BEGIN")
    conn.execute("UPDATE accounts SET balance = 0")
    pool.release(conn)
    again = pool.acquire()
    assert not again.raw.in_transaction
    assert again.raw.statements[-1] == "ROLLBACK"


def test_connection_broken_during_reset_is_replaced(make_pool, db):
    pool = make_pool(max_size=1)
    conn = pool.acquire()
    conn.raw.broken = True
    pool.release(conn)
    assert pool.stats().size == 0
    assert pool.stats().discarded == 1
    fresh = pool.acquire()
    assert fresh is not conn and not fresh.raw.broken


def test_broken_reset_hands_the_slot_to_a_waiter(make_pool, db):
    pool = make_pool(max_size=1)
    held = pool.acquire()
    got = []
    t = threading.Thread(target=lambda: got.append(pool.acquire(timeout=2)))
    t.start()
    time.sleep(0.05)
    held.raw.broken = True
    pool.release(held)
    t.join()
    assert len(got) == 1 and got[0] is not held
    assert db.opened == 2


def test_recently_used_connection_is_not_pinged(make_pool, db):
    clock = FakeClock()
    pool = make_pool(clock=clock, max_size=2, health_check_after=30)
    conn = pool.acquire()
    pool.release(conn)
    conn.raw.broken = True
    clock.advance(10)
    assert pool.acquire() is not None  # not idle long enough to ping: we get it, broken or not
    # (the caller finds out on first use; that's the price of not pinging every time)


def test_dead_connection_found_by_ping(make_pool, db):
    clock = FakeClock()
    pool = make_pool(clock=clock, max_size=2, health_check_after=30)
    conn = pool.acquire()
    pool.release(conn)
    conn.raw.broken = True
    clock.advance(31)
    fresh = pool.acquire()
    assert fresh is not conn
    assert pool.stats().discarded == 1


def test_connection_older_than_max_lifetime_is_not_handed_out(make_pool, db):
    clock = FakeClock()
    pool = make_pool(clock=clock, max_size=2, max_lifetime=100, health_check_after=1000)
    conn = pool.acquire()
    pool.release(conn)
    clock.advance(100)
    assert pool.acquire() is not conn
    assert conn.raw.is_closed


def test_reaper_closes_idle_connections_above_min_idle(make_pool, db):
    clock = FakeClock()
    pool = make_pool(clock=clock, max_size=4, min_idle=1, idle_timeout=60)
    conns = [pool.acquire() for _ in range(3)]
    for c in conns:
        pool.release(c)
    clock.advance(61)
    pool.reap()
    stats = pool.stats()
    assert stats.idle == 1 and stats.size == 1
    assert db.open_connections == 1


def test_reaper_tops_up_to_min_idle(make_pool, db):
    pool = make_pool(max_size=4, min_idle=2)
    pool.reap()
    assert pool.stats().idle == 2 and pool.stats().size == 2


def test_reaper_replaces_connections_past_max_lifetime(make_pool, db):
    clock = FakeClock()
    pool = make_pool(clock=clock, max_size=4, min_idle=2, max_lifetime=100)
    pool.reap()
    old = {c.raw.id for c in pool._idle}
    clock.advance(100)
    pool.reap()
    assert pool.stats().idle == 2
    assert not old & {c.raw.id for c in pool._idle}


def test_close_fails_waiters_and_closes_idle(make_pool, db):
    pool = make_pool(max_size=1)
    held = pool.acquire()
    errors = []

    def waiter():
        try:
            pool.acquire(timeout=2)
        except Exception as exc:
            errors.append(exc)

    t = threading.Thread(target=waiter)
    t.start()
    time.sleep(0.05)
    pool.close()
    t.join()
    assert len(errors) == 1 and isinstance(errors[0], PoolClosed)
    pool.release(held)  # released after close: closed, not pooled
    assert held.raw.is_closed
    assert pool.stats().size == 0
    with pytest.raises(PoolClosed):
        pool.acquire()


def test_releasing_a_foreign_connection_is_an_error(make_pool):
    pool = make_pool(max_size=1)
    other = make_pool(max_size=1)
    conn = other.acquire()
    with pytest.raises(ValueError):
        pool.release(conn)
    other.release(conn)


def test_double_release_is_an_error(make_pool):
    pool = make_pool(max_size=1)
    conn = pool.acquire()
    pool.release(conn)
    with pytest.raises(ValueError):
        pool.release(conn)


def test_failed_connect_gives_the_slot_back(make_pool, db):
    pool = make_pool(max_size=1)
    db.fail_connect = True
    with pytest.raises(Exception):
        pool.acquire()
    assert pool.stats().size == 0
    db.fail_connect = False
    assert pool.acquire() is not None
