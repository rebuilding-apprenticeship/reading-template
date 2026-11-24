"""Tests for the CRM customer sync job."""

from __future__ import annotations

import threading

import pytest

from crmsync import CrmError, SyncScheduler, TokenBucket, format_crm_timestamp
from sandbox.fake_crm import utc

# --- sync ---------------------------------------------------------------------------------------


def test_first_sync_imports_all_customers(crm, store, make_sync):
    crm.seed(3)
    result = make_sync().run()
    assert result.customers == 3
    assert store.count() == 3
    assert store.get("c0002")["email"] == "c0002@example.com"


def test_running_twice_does_not_create_duplicates(crm, store, make_sync, clock):
    crm.seed(5)
    sync = make_sync()
    sync.run()
    clock.advance(300)
    sync.run()
    assert store.count() == 5


def test_first_sync_requests_everything(crm, make_sync):
    crm.seed(2)
    make_sync().run()
    assert "updated_since" not in crm.requests[0]


def test_incremental_sync_sends_the_watermark(crm, make_sync, clock):
    crm.seed(2)
    sync = make_sync()
    started = clock()
    sync.run()
    clock.advance(300)
    sync.run()
    assert crm.requests[-1]["updated_since"] == utc(started)


def test_incremental_sync_picks_up_changes(crm, store, make_sync, clock):
    crm.seed(3)
    sync = make_sync()
    sync.run()
    clock.advance(120)
    crm.put("c0002", name="Renamed Ltd")
    clock.advance(180)
    sync.run()
    assert store.get("c0002")["name"] == "Renamed Ltd"
    assert store.count() == 3


def test_skips_records_without_an_id(crm, store, make_sync):
    crm.seed(2)
    crm.customers["broken"] = {"id": "", "name": "x", "email": "x", "updated_at": utc(crm.clock())}
    assert make_sync().run().customers == 2
    assert store.count() == 2


def test_watermark_is_stored(store, make_sync, crm, clock):
    crm.seed(1)
    result = make_sync().run()
    assert store.get_watermark() == result.watermark


# --- retries ------------------------------------------------------------------------------------


def test_retries_server_errors(crm, store, make_sync, sleeps):
    crm.seed(2)
    crm.fail_next(2, status=503)
    make_sync().run()
    assert store.count() == 2
    assert len(sleeps) == 2


def test_retries_rate_limit_responses(crm, store, make_sync):
    crm.seed(2)
    crm.fail_next(1, status=429, retry_after=1)
    make_sync().run()
    assert store.count() == 2
    assert crm.status_log == [429, 200]


def test_backoff_is_exponential(crm, make_sync, sleeps):
    crm.seed(1)
    crm.fail_next(3, status=502)
    make_sync().run()
    assert sleeps == [0.5, 1.0, 2.0]


def test_connection_errors_are_retried(crm, store, make_client):
    crm.seed(1)
    calls = {"n": 0}
    real_get = crm.get

    def flaky(path, params):
        calls["n"] += 1
        if calls["n"] == 1:
            raise ConnectionResetError("reset by peer")
        return real_get(path, params)

    crm.get = flaky
    page = make_client().fetch_page(1, 50)
    assert len(page.customers) == 1


def test_permanent_errors_raise(crm, make_sync):
    crm.fail_next(1, status=401)
    with pytest.raises(CrmError):
        make_sync().run()


# --- store --------------------------------------------------------------------------------------


def test_upsert_is_idempotent(store):
    record = {"id": "c1", "name": "A", "email": "a@example.com", "updated_at": "2026-11-16T09:00:00"}
    store.upsert_many([record])
    store.upsert_many([record, {**record, "name": "B"}])
    assert store.count() == 1
    assert store.get("c1")["name"] == "B"


# --- rate limiting ------------------------------------------------------------------------------


class ManualTime:
    def __init__(self) -> None:
        self.now = 0.0
        self.slept: list[float] = []

    def clock(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.slept.append(seconds)
        self.now += seconds


def test_rate_limiter_allows_a_burst():
    t = ManualTime()
    bucket = TokenBucket(rate=2, capacity=3, clock=t.clock, sleep=t.sleep)
    for _ in range(3):
        bucket.acquire()
    assert t.slept == []


def test_rate_limiter_spaces_requests_after_the_burst():
    t = ManualTime()
    bucket = TokenBucket(rate=2, capacity=1, clock=t.clock, sleep=t.sleep)
    for _ in range(5):
        bucket.acquire()
    assert t.now == pytest.approx(2.0)


def test_rate_limiter_rejects_bad_settings():
    with pytest.raises(ValueError):
        TokenBucket(rate=0, capacity=1)


# --- scheduling ---------------------------------------------------------------------------------


def test_scheduler_runs_repeatedly_and_survives_failures():
    ran = threading.Event()
    calls = []

    def job():
        calls.append(1)
        if len(calls) == 1:
            raise RuntimeError("CRM down")
        if len(calls) >= 3:
            ran.set()

    scheduler = SyncScheduler(job, interval=0.01)
    scheduler.start()
    assert ran.wait(2), "the scheduler stopped running the job"
    scheduler.stop(timeout=1)
    assert scheduler.failures == 1
    assert scheduler.runs >= 3


def test_format_crm_timestamp():
    assert format_crm_timestamp(1794819600) == "2026-11-16T09:00:00"
