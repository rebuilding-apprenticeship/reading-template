"""A fake CRM customer API for tests and experiments. Not part of the generated code.

It behaves like the real CRM as its API documentation describes it (see ../README.md):

- ``GET /v2/customers?page=&per_page=&updated_since=`` returns customers whose
  ``updated_at`` is at or after ``updated_since``, ordered by ``updated_at`` then id,
  1-based pages, with ``total_pages``.
- Every timestamp, in and out, is UTC, formatted ``YYYY-MM-DDTHH:MM:SS`` with no offset.

Fault modes you can switch on:

- ``fail_next(n, status=503, retry_after=None)``: the next n requests fail with that status
  (and a ``Retry-After`` header in seconds, if given). 429 is the CRM's rate-limit answer.
- ``latency``: a function returning seconds per request; the fake calls ``sleep`` with it.
- ``before_request``: a hook called with (fake, params) before each request is answered.
  Use it to change records between pages, which makes pages shift and overlap,
  as they do on the real CRM when customers are edited during a sync.

``requests`` records the params of every request, in order, and ``status_log`` what was answered.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Callable

FORMAT = "%Y-%m-%dT%H:%M:%S"


def utc(epoch_seconds: float) -> str:
    return time.strftime(FORMAT, time.gmtime(epoch_seconds))


def parse_utc(text: str) -> float:
    import calendar

    return float(calendar.timegm(time.strptime(text, FORMAT)))


@dataclass(frozen=True)
class FakeResponse:
    status: int
    headers: dict[str, str]
    body: Any


@dataclass
class FakeCrm:
    clock: Callable[[], float] = time.time
    max_per_page: int = 100
    latency: Callable[[], float] = lambda: 0.0
    sleep: Callable[[float], None] = lambda s: None
    before_request: Callable[["FakeCrm", dict[str, Any]], None] | None = None
    customers: dict[str, dict[str, Any]] = field(default_factory=dict)
    requests: list[dict[str, Any]] = field(default_factory=list)
    status_log: list[int] = field(default_factory=list)
    _faults: list[tuple[int, float | None]] = field(default_factory=list)

    # --- data -----------------------------------------------------------------------------------

    def put(self, crm_id: str, name: str | None = None, email: str | None = None, at: float | None = None) -> None:
        """Create or edit a customer. Its updated_at becomes `at` (default: the fake's clock)."""
        old = self.customers.get(crm_id, {})
        self.customers[crm_id] = {
            "id": crm_id,
            "name": name if name is not None else old.get("name", f"Customer {crm_id}"),
            "email": email if email is not None else old.get("email", f"{crm_id}@example.com"),
            "updated_at": utc(self.clock() if at is None else at),
        }

    def seed(self, n: int, at: float | None = None, step: float = 1.0) -> None:
        """Create n customers c0001… with updated_at one `step` apart, ending at `at` (default: now)."""
        end = self.clock() if at is None else at
        for i in range(n):
            self.put(f"c{i + 1:04d}", at=end - (n - 1 - i) * step)

    # --- faults ---------------------------------------------------------------------------------

    def fail_next(self, n: int, status: int = 503, retry_after: float | None = None) -> None:
        self._faults.extend([(status, retry_after)] * n)

    # --- the API --------------------------------------------------------------------------------

    def get(self, path: str, params: dict[str, Any]) -> FakeResponse:
        self.requests.append(dict(params))
        self.sleep(self.latency())
        if self.before_request:
            self.before_request(self, dict(params))
        if self._faults:
            status, retry_after = self._faults.pop(0)
            self.status_log.append(status)
            headers = {"Retry-After": str(int(retry_after))} if retry_after is not None else {}
            return FakeResponse(status, headers, {"error": "unavailable" if status >= 500 else "rate limited"})
        if path != "/v2/customers":
            self.status_log.append(404)
            return FakeResponse(404, {}, {"error": "not found"})
        try:
            page = int(params.get("page", 1))
            per_page = int(params.get("per_page", 50))
            since = params.get("updated_since")
            if since is not None:
                parse_utc(since)  # the real CRM answers 400 to a malformed timestamp
        except (TypeError, ValueError):
            self.status_log.append(400)
            return FakeResponse(400, {}, {"error": "bad request"})
        if page < 1 or not 1 <= per_page <= self.max_per_page:
            self.status_log.append(400)
            return FakeResponse(400, {}, {"error": "bad page or per_page"})

        rows = sorted(self.customers.values(), key=lambda c: (c["updated_at"], c["id"]))
        if since is not None:
            rows = [c for c in rows if c["updated_at"] >= since]
        total_pages = max(1, -(-len(rows) // per_page))
        chunk = rows[(page - 1) * per_page : page * per_page]
        self.status_log.append(200)
        return FakeResponse(200, {}, {"data": [dict(c) for c in chunk], "page": page,
                                      "per_page": per_page, "total_pages": total_pages})
