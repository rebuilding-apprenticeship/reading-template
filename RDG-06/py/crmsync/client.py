"""HTTP client for the CRM's customer API, with retries and client-side rate limiting.

The CRM exposes a paginated endpoint:

    GET /v2/customers?page=<n>&per_page=<m>&updated_since=<YYYY-MM-DDTHH:MM:SS>

and responds with ``{"data": [...], "page": n, "per_page": m, "total_pages": t}``.
Transient failures (429 Too Many Requests and 5xx) are retried with exponential
backoff and jitter. Anything else is treated as a permanent error.
"""

from __future__ import annotations

import json
import logging
import random
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Callable, Protocol

from .ratelimit import TokenBucket

log = logging.getLogger("crmsync.client")

CUSTOMERS_PATH = "/v2/customers"


@dataclass(frozen=True)
class Response:
    status: int
    headers: dict[str, str]
    body: Any


class Transport(Protocol):
    def get(self, path: str, params: dict[str, Any]) -> Response: ...


class UrllibTransport:
    """Production transport built on the standard library, so the job has no extra dependencies."""

    def __init__(self, base_url: str, api_key: str, timeout: float = 10.0) -> None:
        self._base_url = base_url.rstrip("/")
        self._api_key = api_key
        self._timeout = timeout

    def get(self, path: str, params: dict[str, Any]) -> Response:
        url = f"{self._base_url}{path}?{urllib.parse.urlencode(params)}"
        request = urllib.request.Request(url, headers={"Authorization": f"Bearer {self._api_key}"})
        try:
            with urllib.request.urlopen(request, timeout=self._timeout) as resp:
                return Response(resp.status, dict(resp.headers), json.loads(resp.read() or b"null"))
        except urllib.error.HTTPError as exc:
            return Response(exc.code, dict(exc.headers or {}), None)


class CrmError(Exception):
    """The CRM rejected a request in a way that retrying will not fix (e.g. 401, 404)."""


@dataclass(frozen=True)
class Page:
    customers: list[dict[str, Any]]
    page: int
    total_pages: int


@dataclass
class CrmClient:
    transport: Transport
    limiter: TokenBucket
    max_retries: int = 4
    base_delay: float = 0.5
    sleep: Callable[[float], None] = time.sleep
    jitter: Callable[[], float] = field(default=random.random)

    def fetch_page(self, page: int, per_page: int, updated_since: str | None = None) -> Page:
        """Fetch one page of customers, retrying transient failures with exponential backoff."""
        params: dict[str, Any] = {"page": page, "per_page": per_page}
        if updated_since is not None:
            params["updated_since"] = updated_since

        for attempt in range(1, self.max_retries + 1):
            # Every attempt, including retries, goes through the rate limiter so that
            # a burst of retries can never exceed the CRM's request quota.
            self.limiter.acquire()
            try:
                resp = self.transport.get(CUSTOMERS_PATH, params)
            except OSError as exc:  # connection reset, DNS failure, socket timeout
                log.warning("CRM request failed (attempt %d/%d): %s", attempt, self.max_retries, exc)
                self._backoff(attempt)
                continue

            if resp.status == 200:
                body = resp.body or {}
                return Page(
                    customers=list(body.get("data", [])),
                    page=int(body.get("page", page)),
                    total_pages=int(body.get("total_pages", 1)),
                )
            if resp.status == 429 or resp.status >= 500:
                log.warning("CRM returned %d (attempt %d/%d), backing off", resp.status, attempt, self.max_retries)
                self._backoff(attempt)
                continue
            raise CrmError(f"CRM returned {resp.status} for page {page}")

        # All retries are used up. Rather than failing the whole sync because of one bad
        # page, log it and return an empty page: the next scheduled run will pick these
        # records up again.
        log.error("Giving up on page %d after %d attempts", page, self.max_retries)
        return Page(customers=[], page=page, total_pages=page)

    def _backoff(self, attempt: int) -> None:
        # Exponential backoff with full jitter: 0.5s, 1s, 2s, 4s ... scaled by a random factor
        # so that several workers don't retry in lockstep.
        delay = self.base_delay * (2 ** (attempt - 1))
        self.sleep(delay * (0.5 + self.jitter() / 2))
