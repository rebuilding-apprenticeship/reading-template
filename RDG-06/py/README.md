# crmsync (Python): agent-generated

An agent was given the ticket below and the CRM's API notes, and produced the package in `crmsync/` and the tests in `tests/test_sync.py`. The tests pass. Nobody has reviewed it yet. That's you.

> **Ticket CRM-311.** Add a background job that syncs customer records from the CRM API every 5 minutes, with retries and rate limiting. Must not create duplicates.

| File | What it is |
|---|---|
| `crmsync/__init__.py` | the package's exports, and `build()`, which wires up the production job |
| `crmsync/client.py` | the CRM API client: one page per call, retries, rate limiting |
| `crmsync/ratelimit.py` | a token bucket |
| `crmsync/store.py` | SQLite tables for customers and the sync watermark |
| `crmsync/sync.py` | one sync run: page through what changed since last time, upsert it, move the watermark |
| `crmsync/scheduler.py` | runs the sync every 5 minutes on a background thread |
| `tests/test_sync.py`, `tests/conftest.py` | the agent's tests (18, all passing) |
| `sandbox/fake_crm.py` | **not generated:** a fake CRM for tests and experiments, written by the course team |
| `tests/test_issues.py` | your tests (you create it) |

About 400 lines of generated code across six files. Run the tests with `python run.py run RDG-06`.

## The CRM's customer API (from the CRM vendor's documentation)

```
GET /v2/customers?page=<n>&per_page=<m>[&updated_since=<timestamp>]
Authorization: Bearer <api key>
```

- `page` starts at 1. `per_page` is 1 to 100.
- `updated_since` returns only customers whose `updated_at` is at or after it. Customers are ordered by `updated_at`, then id.
- **All timestamps are UTC**, in and out, formatted `YYYY-MM-DDTHH:MM:SS`, with no offset and no fraction. Anything else is a 400.
- `200` body: `{"data": [{"id", "email", "name", "updated_at", …}], "page": n, "per_page": m, "total_pages": t}`. With no matches, `total_pages` is 1 and `data` is empty.
- `429 Too Many Requests` when you exceed 5 requests per second per API key. The `Retry-After` header says how many seconds to wait. Keys that keep ignoring it are suspended for an hour.
- `5xx`: temporary. Retry later.
- Records can change while you page through them. When one does, it moves to the end of the ordering, so pages can shift and overlap.

## The fake CRM

`sandbox/fake_crm.py` behaves as the documentation above says, in-process, on a clock you control. The fixtures in `tests/conftest.py` give you one per test, with the clock stopped at 2026-11-16 09:00:00 UTC:

```python
def test_something(crm, store, make_sync, clock, sleeps):
    crm.seed(3)                        # customers c0001..c0003, updated a second apart, ending now
    crm.put("c0002", name="New name")  # create or edit one; its updated_at becomes the clock's time
    crm.fail_next(2, status=503)       # the next two requests fail (status=429, retry_after=30 for rate limits)
    crm.before_request = lambda fake, params: ...   # change data between pages
    result = make_sync(per_page=50).run()
    clock.advance(300)                 # five minutes later
    crm.requests                       # the params of every request, in order
    sleeps                             # every backoff sleep the client asked for, in seconds
```

`make_sync()` builds the real `CustomerSync` and `CrmClient` around the fake, with a no-op sleep (recorded in `sleeps`) and the rate limiter set high enough not to matter. `store` is the real `CustomerStore`, in memory.

The tests import `crmsync` through `conftest.py`, which lets the exercise checks point them at another build of the package. Leave that part as it is.
